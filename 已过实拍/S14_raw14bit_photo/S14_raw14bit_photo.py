#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S14_raw14bit_photo.py —— 真 14-bit RAW 静态读出（DC-S9 MC8259 / FW 0210，100% RAM-only）

子命令：
    selftest            离线自检（地址护栏 / 规格自洽 / P06 固件镜像 stock 比对 / edits.json 交叉核对）
    status              读取真机当前状态（PATCHED / STOCK / OTHER）
    apply               预检 → 写入 3 个 qword → 回读校验
    verify              回读校验
    restore             还原至原厂
    export-txt          导出纯文本 eq 脚本（为后续 SD 卡模块做准备）
    judge <RW2...>      按验收判据判定实拍 RW2（tag10 / 峰值 / >4095 / 补零检测 / 文件尺寸）

铁律：100% RAM-only（断电即复原）；写前必须 _check_camera（DC-S9 + FW 0210）；
预检发现任何 qword 既不是 stock 也不是 patch，即中止不写任何字节。
照片路径判 PASS 后仍需肉眼确认无花屏/黑帧；本工具 judge 只给数据判据，终判需人。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import struct
import sys
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_FILE = "S14_raw14bit_photo.json"
ALLOW_MLPRORES_SCRATCH = False
MODE_CROSSCHECK = None
MODE_CROSSCHECK_KIND = None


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


# ------------------------------------------------------------------ 判据：RW2 实拍裁定

def _ifd0_tag10(path: str):
    """读 TIFF/RAW 第一大端/小端 IFD0 的 tag 10（BitsPerSample）。返回 (value, endian) 或 (None, why)。"""
    try:
        with open(path, "rb") as f:
            head = f.read(8192)
    except Exception as e:
        return None, "close-fail:%s" % e
    if head[:2] == b"II":
        bo = "<"
    elif head[:2] == b"MM":
        bo = ">"
    else:
        return None, "no-tiff-header"
    try:
        ifd0 = struct.unpack_from(bo + "I", head, 4)[0]
        n = struct.unpack_from(bo + "H", head, ifd0)[0]
    except Exception:
        return None, "bad-ifd0"
    for i in range(n):
        o = ifd0 + 2 + i * 12
        if o + 12 > len(head):
            break
        tag, typ, cnt = struct.unpack_from(bo + "HHI", head, o)
        if tag == 10:
            if typ == 3 and cnt == 1:
                return struct.unpack_from(bo + "H", head, o + 8)[0], bo
            if typ == 4 and cnt == 1:
                return struct.unpack_from(bo + "I", head, o + 8)[0], bo
            return None, "tag10-type%d-cnt%d" % (typ, cnt)
    return None, "tag10-absent"


def cmd_judge(a) -> int:
    try:
        import numpy as np
        import rawpy
    except Exception as e:
        print("[FAIL] 需要 rawpy + numpy：%s" % e)
        return 2

    files: List[str] = []
    for pat in a.files:
        files.extend(sorted(glob.glob(pat)) if any(ch in pat for ch in "*?[") else [pat])
    if not files:
        print("[FAIL] 没有可判定的 RW2")
        return 2

    print("=== S14 RAW 14-bit 判据 ===")
    print("判据：tag10==14 且 峰值 >= %d 且 >4095 像素数 >0 且 暗部直方图无间隔 2 空洞（排除 12bit<<2 补零）"
          % a.peak_min)
    overall_pass = True
    overall_exposed = False

    rows = []
    for p in files:
        if not os.path.isfile(p):
            print("  [SKIP] %s 不存在" % p)
            overall_pass = False
            continue
        size = os.path.getsize(p)
        tag10, info = _ifd0_tag10(p)
        with rawpy.imread(p) as raw:
            a_img = raw.raw_image
            black = list(raw.black_level_per_channel)
            white = int(raw.white_level)
            np_a = np.asarray(a_img)
            peak = int(np_a.max())
            n_gt4095 = int((np_a > 4095).sum())
            n_gt8191 = int((np_a > 8191).sum())
            n_at_peak = int((np_a == peak).sum())
            # 暗部补零检测：取 5 分位起的 200 级窗口，看是否有 0 计数格
            lo = int(np.percentile(np_a, 5))
            band = np_a[(np_a >= lo) & (np_a < lo + 200)]
            hist = np.bincount((band - lo).astype(np.int32), minlength=200)
            zero_cells = int((hist == 0).sum())
        exposed = n_gt8191 > 0 or peak >= a.peak_min
        overall_exposed = overall_exposed or exposed

        c_tag = (tag10 == 14)
        c_peak = peak >= a.peak_min
        c_pix = n_gt4095 > 0
        c_pad = zero_cells <= a.max_zero_cells
        verdict = "PASS" if (c_tag and c_peak and c_pix and c_pad and exposed) else (
            "NORMAL-EXPOSURE(未削顶，不计入14bit裁定)" if not exposed else "FAIL")
        if verdict == "FAIL":
            overall_pass = False
        rows.append((os.path.basename(p), size, tag10, info, black, white, peak,
                     n_gt4095, n_gt8191, n_at_peak, zero_cells, exposed, verdict))
        print("  %-14s size=%9d tag10=%-3s peak=%5d >4095=%-8d >8191=%-8d at_peak=%-7d "
              "dark_zero_cells=%d exposed=%s -> %s"
              % (os.path.basename(p), size, tag10, peak, n_gt4095, n_gt8191,
                 n_at_peak, zero_cells, "Y" if exposed else "n", verdict))

    if not overall_exposed:
        print("结果：无法裁定（没有任何一张过曝/满量程帧；必须补拍过曝组才能判 14-bit）")
        return 2
    print("结果：%s" % ("PASS（真 14-bit 读出，非高位补零）" if overall_pass else "FAIL（见上表逐项）"))
    if overall_pass:
        print("提示：数据判决 PASS 不等于画质 PASS，仍需肉眼看 RW2/JPEG 是否有花屏、分块、果冻异常。")
    return 0 if overall_pass else 1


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
        stk, pat = _u64(q["stock"]), _u64(q["patch"])
        chk(stk != pat, "0x%09x stock != patch（0x%016x -> 0x%016x）" % (va, stk, pat))

    blobs = spec.get("blobs", [])
    blob_ranges = []
    for b in blobs:
        bva, blen = _u64(b["va"]), int(b["len"])
        raw = blob_bytes(b)
        chk(len(raw) == blen and blen % 8 == 0, "blob %s 长度=%d B (8B 对齐)" % (b["name"], blen))
        bf = os.path.join(HERE, b["file"])
        chk(os.path.isfile(bf) and open(bf, "rb").read() == raw, "文件 %s 与 data_hex 逐字节一致" % b["file"])
        blob_ranges.append((bva, bva + blen - 1))

    for va in vas:
        for lo, hi in blob_ranges:
            chk(not (lo <= va <= hi), "qword 0x%09x 不与 blob [0x%09x..0x%09x] 重叠" % (va, lo, hi))

    apply_lines, apply_ops = build_apply(spec)
    restore_lines, restore_ops = build_restore(spec, zero_blob=True)
    chk(len(apply_ops) == len(qwords), "apply eq 条数 = qword 条数（%d）" % len(apply_ops))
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

    # 与本组原始 edits.json 交叉核对（若在仓内）
    edits_rel = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                             "开发者提交", "静态画质修复", "02_真14-bit_RAW", "edits.json")
    if os.path.isfile(edits_rel):
        try:
            ed = json.load(open(edits_rel, encoding="utf-8"))
            got = {_u64(q["va"]): (_u64(q["stock"]), _u64(q["patch"])) for q in qwords}
            # 1) 每条 32 位 edit：edits 里的 expected 必须与 spec stock 的同半字一致；
            #    把 patched 套进 spec stock，结果必须等于 spec patch。
            bad_expect, bad_patch, touched = [], [], set()
            for e in ed.get("edits", []):
                va = int(e["va"], 16)
                exp, pat = int(e["expected"], 16), int(e["patched"], 16)
                qva = va & ~7
                shift = 32 if (va & 4) else 0
                m = 0xFFFFFFFF << shift
                stk, sub = got.get(qva, (None, None))
                if stk is None:
                    bad_patch.append("0x%09x 不在 spec" % va)
                    continue
                touched.add(qva)
                if ((stk & m) >> shift) != exp:
                    bad_expect.append("0x%09x spec_stock=0x%X edits_expected=0x%X"
                                      % (va, (stk & m) >> shift, exp))
                merged = (stk & ~m) | (pat << shift)
                if merged != sub:
                    bad_patch.append("0x%09x merged=0x%016x spec_patch=0x%016x" % (va, merged, sub))
            chk(not bad_expect, "edits.json expected 与 spec stock 同半字一致（不符：%s）"
                % (", ".join(bad_expect) if bad_expect else "无"))
            chk(not bad_patch, "edits.json patched 套入 spec stock 后等于 spec patch（不符：%s）"
                % (", ".join(bad_patch) if bad_patch else "无"))
            # 2) 反向：spec 里所有「有改动」的 qword 必须都在 edits.json 的触及范围内
            extra = [("0x%09x" % va) for va, (stk, pat) in got.items()
                     if stk != pat and va not in touched]
            chk(not extra, "spec 无 edits.json 之外的额外改动（越界：%s）"
                % (", ".join(extra) if extra else "无"))
            # 3) 覆盖度：edits 的 4 处 edit 应正好合并成 len(touched) 个 qword
            chk(len(touched) == len([va for va, (s, p) in got.items() if s != p]),
                "edits %d 处 → %d 个 qword，与 spec 改动 qword 数一致"
                % (len(ed.get("edits", [])), len(touched)))
        except Exception as e:
            chk(False, "edits.json 交叉核对异常：%s" % e)

    if MODE_CROSSCHECK:
        pass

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
        print("  [NEXT] 拔 USB 线 → 切换一次照片风格（强制 ISP 位深重载）→ 拍过曝 + 正常各 2 张以上 RAW+JPEG")
        print("  [NEXT] python -X utf8 %s judge H:/DCIM/*_PANA/P1*.RW2" % os.path.basename(__file__))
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
    ap = argparse.ArgumentParser(description="S14_raw14bit_photo —— 真 14-bit RAW 静态读出（sensor mode 数据表路径）")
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

    p = sub.add_parser("judge", help="按判据裁定实拍 RW2（14-bit 真伪）")
    p.add_argument("files", nargs="+", help="RW2 路径或 glob")
    p.add_argument("--peak-min", type=int, default=16383, help="饱和帧峰值下限（默认 16383，容差可降到 16000）")
    p.add_argument("--max-zero-cells", type=int, default=0, help="暗部 200 级窗口允许的 0 计数格数（默认 0，即不得有空洞）")
    p.set_defaults(fn=cmd_judge)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
