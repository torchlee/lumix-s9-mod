#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""X422_4K_5994p.py —— Track X4 · 4K Open Gate 变形宽银幕 59.94p (H.264 10-bit 4:2:2)（DC-S9 MC8259 / FW 0210，100% RAM-only）

子命令：
    selftest            离线自检（地址护栏 / 规格自洽 / 固件镜像 stock 比对 / 交叉核对）
    status              读取真机当前状态（PATCHED / STOCK / OTHER + blobs）
    apply               预检 → 写入 blobs → scratch → fw/gates → pointers → 回读校验
    verify              回读校验
    restore             逆序还原（pointers → fw/gates → 清零 scratch/blobs）
    export-txt          导出纯文本 eq 脚本（为后续 SD 卡模块做准备）

铁律：100% RAM-only（断电即复原）；写前必须 _check_camera（DC-S9 + FW 0210）；
预检发现任何 qword 既不是 stock 也不是 patch、或 blob 非法，即中止不写任何字节。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = "x422_4k_5994p.json"
ALLOW_MLPRORES_SCRATCH = False
MODE_CROSSCHECK = 'x422_4k_5994p'
MODE_CROSSCHECK_KIND = 'x422'


def _find_tools_dir() -> str:
    cur = HERE
    for _ in range(6):
        cand = os.path.join(cur, "tools")
        if os.path.isfile(os.path.join(cand, "mlprores.py")):
            return cand
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.path.join(os.path.dirname(HERE), "tools")


TOOLS = _find_tools_dir()
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import fw_locate as _fwl   # noqa: E402
import mlprores as mp      # noqa: E402
import mls9txt             # noqa: E402
import s9direct as sd      # noqa: E402

IMAGES = [
    ("P05", "p05", 0x10F925E00),
    ("P06", "p06", 0x11C336000),
    ("P09", "p09", 0x11ECF6000),
]


def _u64(v) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def load_spec() -> dict:
    with open(os.path.join(HERE, SPEC_FILE), encoding="utf-8") as f:
        return json.load(f)


def _check_writable_ext(va: int, size: int = 8) -> str:
    if mls9txt.EEPROM_LO <= va <= mls9txt.EEPROM_HI:
        raise mls9txt.WriteError("EEPROM 禁区: 0x%09x" % va)
    if ALLOW_MLPRORES_SCRATCH and 0x11E5AA400 <= va and va + size - 1 <= 0x11E5AA7FF:
        return "scratch-mlprores"
    return mls9txt.check_writable(va, size)


def _eq_line_ext(va: int, qword: int) -> str:
    _check_writable_ext(va, 8)
    return "eq %08x %016x" % (va, qword & 0xFFFFFFFFFFFFFFFF)


def _validate_ops(ops: list) -> None:
    if not ALLOW_MLPRORES_SCRATCH:
        sd.validate(ops)
        return
    for op in ops:
        if op.va & 7:
            raise AssertionError("未对齐写 0x%09x" % op.va)
        _check_writable_ext(op.va, op.size)


def _stage_bucket(q: dict) -> str:
    st = q.get("stage", "")
    if st in ("scratch", "gates", "pointers", "fw", "code", "lv"):
        return st
    part = q.get("part", "")
    if part.startswith("scratch"):
        return "scratch"
    return "fw"


def split_stages(spec: dict) -> Tuple[List[dict], List[dict], List[dict]]:
    """Return (scratch_qwords, fw_or_gates_qwords, pointer_qwords)."""
    scr, fw, ptrs = [], [], []
    for q in spec["qwords"]:
        b = _stage_bucket(q)
        if b == "scratch":
            scr.append(q)
        elif b == "pointers":
            ptrs.append(q)
        else:
            fw.append(q)
    return scr, fw, ptrs


def blob_bytes(b: dict) -> bytes:
    return bytes.fromhex(b["data_hex"])


def build_apply(spec: dict) -> Tuple[List[str], list]:
    """写序：blobs -> scratch qwords -> fw/gates qwords -> pointers（指针最后切）。"""
    lines: List[str] = []
    for b in spec.get("blobs", []):
        bva = _u64(b["va"])
        data = blob_bytes(b)
        for off in range(0, len(data), 8):
            lines.append(_eq_line_ext(bva + off, struct.unpack_from("<Q", data, off)[0]))
    scr, fw, ptrs = split_stages(spec)
    for q in scr + fw + ptrs:
        lines.append(_eq_line_ext(_u64(q["va"]), _u64(q["patch"])))
    return lines, sd.parse_ops(lines)


def build_restore(spec: dict, zero_blob: bool = True) -> Tuple[List[str], list]:
    """还原序：pointers 先复原 -> fw/gates 逆序 -> scratch 清零 -> blobs 清零。"""
    lines: List[str] = []
    scr, fw, ptrs = split_stages(spec)
    for q in reversed(ptrs):
        lines.append(_eq_line_ext(_u64(q["va"]), _u64(q["stock"])))
    for q in reversed(fw):
        lines.append(_eq_line_ext(_u64(q["va"]), _u64(q["stock"])))
    if zero_blob:
        for q in reversed(scr):
            lines.append(_eq_line_ext(_u64(q["va"]), _u64(q["stock"])))
        for b in reversed(spec.get("blobs", [])):
            bva = _u64(b["va"])
            for off in range(0, int(b["len"]), 8):
                lines.append(_eq_line_ext(bva + off, 0))
    return lines, sd.parse_ops(lines)


# ------------------------------------------------------------------ 串口读/写

def read_u64(c, va: int) -> int:
    base = va & ~0xF
    blk = mp._dq_bytes(c, base, 16)
    return struct.unpack_from("<Q", blk, va - base)[0]


def blob_state(c, b: dict, full: bool = True) -> Tuple[str, str]:
    bva, blen = _u64(b["va"]), int(b["len"])
    want = blob_bytes(b)
    if full:
        cur = mp._dq_bytes(c, bva, blen)
        if cur == want:
            return "BLOB_OK", "%d/%d B 与规格一致" % (blen, blen)
        if not any(cur):
            return "ZERO", "全 0（未打）"
        n_bad = sum(1 for i in range(0, blen, 8) if cur[i:i + 8] != want[i:i + 8])
        return "OTHER", "%d/%d 个 qword 与规格不符" % (n_bad, blen // 8)
    offs = sorted({0, (blen // 2) & ~0xF, max(0, (blen - 16) & ~0xF)})
    wins = [(o, mp._dq_bytes(c, bva + o, 16)) for o in offs]
    bad = [o for o, d in wins if d != want[o:o + 16]]
    if bad:
        if all((not any(d) or all(x == 0xFF for x in d)) for _, d in wins):
            return "ZERO", "抽样 %d 个窗口空白（未打）" % len(wins)
        return "OTHER", "抽样窗口 0x%x 起与规格不符" % bad[0]
    return "BLOB_OK", "抽样 %d 个窗口与规格一致" % len(wins)


def q_state(q: dict, cur: int) -> str:
    if cur == _u64(q["patch"]):
        return "PATCHED"
    stk = _u64(q["stock"])
    if cur == stk:
        return "STOCK"
    if _stage_bucket(q) == "scratch" and stk == 0 and cur == 0xFFFFFFFFFFFFFFFF:
        return "STOCK"
    return "OTHER"


def _open_checked(a):
    c, port = mp._open_console(a.port)
    try:
        sd._check_camera(c, port)
        return c, port
    except Exception:
        try:
            c.close()
        except Exception:
            pass
        raise


def _push_lines(c, ops: list, port: str):
    if not ALLOW_MLPRORES_SCRATCH:
        return sd._push_ops(c, ops, port, print)
    for op in ops:
        mp._eq_bytes(c, op.va, struct.pack("<Q", op.value))
    return c, len(ops)


# ------------------------------------------------------------------ 子命令

def cmd_selftest(a) -> int:
    spec = load_spec()
    ok = fail = 0

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok, fail
        if cond:
            ok += 1
            print("  [OK]   %s" % msg)
        else:
            fail += 1
            print("  [FAIL] %s" % msg)

    print("=== %s selftest ===" % spec["id"])
    chk(spec.get("firmware") == "DC-S9 MC8259 FW 0210", "firmware=%r" % spec.get("firmware"))
    qwords = spec.get("qwords", [])
    vas = [_u64(q["va"]) for q in qwords]
    chk(len(vas) == len(set(vas)), "qwords 地址无重复（%d 条）" % len(vas))

    for q in qwords:
        va = _u64(q["va"])
        try:
            rng = _check_writable_ext(va, 8)
            chk((va & 7) == 0, "0x%09x 可写区间=%s，8B 对齐" % (va, rng))
        except Exception as e:
            chk(False, "0x%09x 可写校验失败：%s" % (va, e))

    blobs = spec.get("blobs", [])
    blob_ranges = []
    for b in blobs:
        bva, blen = _u64(b["va"]), int(b["len"])
        raw = blob_bytes(b)
        chk(len(raw) == blen and blen % 8 == 0, "blob %s 长度=%d B (8B 对齐)" % (b["name"], blen))
        chk(hashlib.sha256(raw).hexdigest() == b["sha256"], "blob %s sha256 一致" % b["name"])
        bf = os.path.join(HERE, b["file"])
        chk(os.path.isfile(bf) and open(bf, "rb").read() == raw, "文件 %s 与 data_hex 逐字节一致" % b["file"])
        try:
            rng = _check_writable_ext(bva, blen)
            chk((bva & 7) == 0, "blob %s 0x%09x..0x%09x 可写区间=%s" % (b["name"], bva, bva + blen - 1, rng))
        except Exception as e:
            chk(False, "blob %s 可写校验失败：%s" % (b["name"], e))
        blob_ranges.append((bva, bva + blen - 1))

    for va in vas:
        for lo, hi in blob_ranges:
            chk(not (lo <= va <= hi), "qword 0x%09x 不与 blob [0x%09x..0x%09x] 重叠" % (va, lo, hi))

    apply_lines, apply_ops = build_apply(spec)
    restore_lines, restore_ops = build_restore(spec, zero_blob=True)
    try:
        _validate_ops(apply_ops)
        chk(True, "apply 计划过护栏校验（%d 条 eq）" % len(apply_ops))
    except Exception as e:
        chk(False, "apply 计划校验失败：%s" % e)
    try:
        _validate_ops(restore_ops)
        chk(True, "restore 计划过护栏校验（%d 条 eq）" % len(restore_ops))
    except Exception as e:
        chk(False, "restore 计划校验失败：%s" % e)

    if not a.no_images:
        imgs = {}
        for pname, pkey, base in IMAGES:
            p = _fwl.find_partition(pkey)
            if p is not None and p.is_file():
                imgs[pname] = (base, p.read_bytes())
        checked_fw = 0
        for q in qwords:
            va = _u64(q["va"])
            stk = _u64(q["stock"])
            for pname, (base, buf) in imgs.items():
                if base <= va <= base + len(buf) - 8:
                    actual = struct.unpack_from("<Q", buf, va - base)[0]
                    if actual != stk:
                        chk(False, "0x%09x stock=0x%016x != %s 镜像 0x%016x" % (va, stk, pname, actual))
                    checked_fw += 1
                    break
        if imgs:
            chk(checked_fw > 0, "固件镜像 stock 逐字节比对（%d 处一致）" % checked_fw)

    if MODE_CROSSCHECK:
        if MODE_CROSSCHECK_KIND == "mlmode_s9":
            want = [ln for ln in mls9txt.build_mode(MODE_CROSSCHECK).lines if ln.startswith("eq ")]
            chk(apply_lines == want, "apply eq 与 mls9txt.build_mode(%r) 逐行一致（%d 条）" % (MODE_CROSSCHECK, len(want)))
        elif MODE_CROSSCHECK_KIND == "x422":
            import mlmode_s9_422_exp as x422
            x422._set_bps(MODE_CROSSCHECK)
            want = [ln for ln in mls9txt.build_mode_422(MODE_CROSSCHECK).lines if ln.startswith("eq ")]
            chk(apply_lines == want, "apply eq 与 mlmode_s9_422_exp(%r) 逐行一致（%d 条）" % (MODE_CROSSCHECK, len(want)))
        elif MODE_CROSSCHECK_KIND == "s0b":
            chk(blob_bytes(blobs[0]) == mls9txt.menu_table_blob(), "s0b_menu_table.bin 与 mls9txt.menu_table_blob() 逐字节一致")
        elif MODE_CROSSCHECK_KIND == "nr0":
            import mlnr0_v2 as nr0
            p06_p = _fwl.find_partition("p06")
            if p06_p:
                qplan = nr0._build_qword_plan(nr0.SITES, p06_p.read_bytes())
                got = [( _u64(q["va"]), _u64(q["stock"]), _u64(q["patch"]) ) for q in qwords]
                want = [(va, stk, pat) for va, (stk, pat, _) in qplan]
                chk(got == want, "28 个 qword 与 mlnr0_v2.SITES 逐条一致")
        elif MODE_CROSSCHECK_KIND == "mlprores":
            chk(blob_bytes(blobs[0]) == mp.build_dispatcher(), "dispatcher.bin 与 mlprores.build_dispatcher() 逐字节一致")
            chk(blob_bytes(blobs[1]) == mp.build_ctl_bytes(level=1, force_mode=0, res_mask=mp.DEFAULT_RES_MASK), "ctl.bin 与 mlprores.build_ctl_bytes() 逐字节一致")
        elif MODE_CROSSCHECK_KIND == "lv32":
            import mlmode_s9 as m9
            _, p06, _, p09 = m9._load_bins()
            lv_ops = m9._lv_aspect_ops(3, 2, route_3_2=True)
            lv_qw = [(va, stk, pat) for va, stk, pat, _ in m9._compile_qwords(lv_ops, p06, p09) if stk != pat]
            got = [(_u64(q["va"]), _u64(q["stock"]), _u64(q["patch"])) for q in qwords]
            chk(got == lv_qw, "22 个 LV qword 与 mlmode_s9._lv_aspect_ops(3,2,route_3_2=True) 逐条一致")

    print("结果：%s（OK %d / FAIL %d）" % ("PASS" if fail == 0 else "FAIL", ok, fail))
    return 0 if fail == 0 else 1


def cmd_export_txt(a) -> int:
    spec = load_spec()
    lines, _ = build_apply(spec)
    tag = spec["id"].upper()
    out_lines = ["echo %s-BEGIN" % tag] + lines + ["echo %s-END" % tag]
    txt = "\r\n".join(out_lines) + "\r\n"
    if a.out:
        with open(a.out, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(out_lines) + "\n")
        print("写出 %s（%d 条 eq）" % (a.out, len(lines)))
    else:
        print(txt, end="")
    return 0


def cmd_status(a) -> int:
    spec = load_spec()
    c, port = _open_checked(a)
    try:
        print("[%s] %s 状态（%s）" % (port, spec["id"], spec["name"]))
        counts = {"PATCHED": 0, "STOCK": 0, "OTHER": 0}
        for q in spec["qwords"]:
            va = _u64(q["va"])
            cur = read_u64(c, va)
            st = q_state(q, cur)
            counts[st] += 1
            if st != "STOCK" or a.verbose:
                print("  %-7s 0x%09x  live=0x%016x  %s" % (st, va, cur, q.get("name", "")))
        print("  合计：PATCHED=%d  STOCK=%d  OTHER=%d（共 %d）"
              % (counts["PATCHED"], counts["STOCK"], counts["OTHER"], len(spec["qwords"])))
        for b in spec.get("blobs", []):
            bst, bdet = blob_state(c, b, full=not a.quick)
            print("  blob 0x%09x (%d B): %s — %s" % (_u64(b["va"]), int(b["len"]), bst, bdet))
        return 0 if counts["OTHER"] == 0 else 1
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_apply(a) -> int:
    spec = load_spec()
    lines, ops = build_apply(spec)
    _validate_ops(ops)
    if a.dry_run:
        print("[DRY-RUN] %s apply：%d 条 eq" % (spec["id"], len(ops)))
        for ln in lines:
            print("  " + ln)
        return 0

    c, port = _open_checked(a)
    try:
        print("[%s] 预检 %s（%d qwords + %d blobs）..."
              % (port, spec["id"], len(spec["qwords"]), len(spec.get("blobs", []))))
        bad = []
        for q in spec["qwords"]:
            va = _u64(q["va"])
            cur = read_u64(c, va)
            if q_state(q, cur) == "OTHER":
                bad.append("0x%09x live=0x%016x (非 stock 也非 patch)" % (va, cur))
        for b in spec.get("blobs", []):
            bst, bdet = blob_state(c, b, full=False)
            if bst == "OTHER":
                bad.append("blob 0x%09x：%s" % (_u64(b["va"]), bdet))
        if bad:
            print("  [ABORT] 预检未通过，未写任何字节：")
            for x in bad:
                print("    " + x)
            return 2

        c, sent = _push_lines(c, ops, port)
        print("  %d 条已发出，回读校验..." % sent)
        problems = []
        for q in spec["qwords"]:
            va = _u64(q["va"])
            cur = read_u64(c, va)
            if cur != _u64(q["patch"]):
                problems.append("0x%09x live=0x%016x != patch=0x%016x" % (va, cur, _u64(q["patch"])))
        for b in spec.get("blobs", []):
            bst, bdet = blob_state(c, b, full=not a.quick)
            if bst != "BLOB_OK":
                problems.append("blob 0x%09x：%s" % (_u64(b["va"]), bdet))
        if problems:
            print("  [FAIL] 回读不符：")
            for p in problems:
                print("    " + p)
            return 1
        print("  [OK] %s 写入并回读校验通过！" % spec["id"])
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_verify(a) -> int:
    spec = load_spec()
    c, port = _open_checked(a)
    try:
        problems = []
        for q in spec["qwords"]:
            va = _u64(q["va"])
            cur = read_u64(c, va)
            if cur != _u64(q["patch"]):
                problems.append("0x%09x live=0x%016x != patch=0x%016x" % (va, cur, _u64(q["patch"])))
        for b in spec.get("blobs", []):
            bst, bdet = blob_state(c, b, full=not a.quick)
            if bst != "BLOB_OK":
                problems.append("blob 0x%09x：%s" % (_u64(b["va"]), bdet))
        if problems:
            print("[%s] [FAIL] %s 校验失败：" % (port, spec["id"]))
            for p in problems:
                print("  " + p)
            return 1
        print("[%s] [OK] %s 全部已就位且校验一致" % (port, spec["id"]))
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_restore(a) -> int:
    spec = load_spec()
    lines, ops = build_restore(spec, zero_blob=not a.keep_blob)
    _validate_ops(ops)
    if a.dry_run:
        print("[DRY-RUN] %s restore：%d 条 eq" % (spec["id"], len(ops)))
        for ln in lines:
            print("  " + ln)
        return 0

    c, port = _open_checked(a)
    try:
        c, sent = _push_lines(c, ops, port)
        print("[%s] restore 已发 %d 条，回读校验..." % (port, sent))
        problems = []
        for q in spec["qwords"]:
            if a.keep_blob and _stage_bucket(q) == "scratch":
                continue
            va = _u64(q["va"])
            cur = read_u64(c, va)
            if q_state(q, cur) != "STOCK":
                problems.append("0x%09x live=0x%016x != stock=0x%016x" % (va, cur, _u64(q["stock"])))
        if not a.keep_blob:
            for b in spec.get("blobs", []):
                bst, bdet = blob_state(c, b, full=False)
                if bst != "ZERO":
                    problems.append("blob 0x%09x 未清零：%s" % (_u64(b["va"]), bdet))
        if problems:
            print("  [FAIL] 还原不符：")
            for p in problems:
                print("    " + p)
            return 1
        print("  [OK] %s 已还原至原厂" % spec["id"])
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="X422_4K_5994p —— Track X4 · 4K Open Gate 变形宽银幕 59.94p (H.264 10-bit 4:2:2)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("selftest", help="离线自检")
    p.add_argument("--no-images", action="store_true")
    p.set_defaults(fn=cmd_selftest)

    p = sub.add_parser("export-txt", help="导出纯文本 eq 脚本")
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_export_txt)

    p = sub.add_parser("status", help="查看真机状态")
    p.add_argument("--port", default=None)
    p.add_argument("--quick", action="store_true")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("apply", help="写入并回读校验")
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--quick", action="store_true")
    p.set_defaults(fn=cmd_apply)

    p = sub.add_parser("verify", help="回读校验")
    p.add_argument("--port", default=None)
    p.add_argument("--quick", action="store_true")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("restore", help="还原至原厂")
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--keep-blob", action="store_true")
    p.set_defaults(fn=cmd_restore)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
