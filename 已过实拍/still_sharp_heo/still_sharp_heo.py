#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""still_stage_kit.py —— 静态画质已实拍模块的统一工具（DC-S9 MC8259 / FW 0210，100% RAM-only）

本文件会被复制到每个 still_* 模块目录下，用 --stage 或目录名区分具体模块。

子命令：
    selftest            离线自检（地址护栏 / 规格自洽 / 固件镜像 stock 比对 / edits.json 交叉核对）
    status              读取真机当前状态（PATCHED / PARTIAL / STOCK / OTHER）
    apply               预检 → 写入 → 回读校验
    verify              回读校验
    restore             还原至原厂
    export-txt          导出纯文本 eq/ed 脚本（为后续 SD 卡模块做准备）
    list                列出本仓已归档的静态模块（含 qword 数 / 写条数）

铁律：100% RAM-only（断电即复原）；写前必须 _check_camera（DC-S9 + FW 0210）；
预检发现任何写入点既不是 stock 也不是 patch，即中止，不写任何字节。

写宽语义（这是本组与 S14 最大的差别）：
    arm64 / u32 的 edit 是 **32 位半字写**。一个 8 B qword 里如果只有一条 32 位 edit，
    另一半字属于原厂另一条真实指令，必须用 `ed` 只写那半字，**绝不能**用 `eq` 整 qword
    写（那会把邻居指令清零）。只有当一个 qword 的两半都被本组 edit 覆盖时，才固化成
    一条 `eq`。spec 里每个 qword 的 `write_mode` 与 `writes` 就是这个决定的落盘形态。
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


# ------------------------------------------------------------------ 规格定位

def discover() -> List[str]:
    """列出本目录下所有 <stage>.json。"""
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, "*.json"))):
        base = os.path.basename(p)
        if base.startswith("_"):
            continue
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        if "qwords" in d and "id" in d:
            out.append(d["id"])
    return out


def pick_stage(a) -> str:
    name = getattr(a, "stage", None)
    avail = discover()
    if name:
        if name not in avail:
            raise SystemExit("未知模块 %r，可选：%s" % (name, ", ".join(avail)))
        return name
    if len(avail) == 1:
        return avail[0]
    # 每个目录只放一个模块；若真有多份，按目录名匹配
    guess = os.path.basename(HERE)
    if guess in avail:
        return guess
    raise SystemExit("本目录有多个模块 %s，请用 --stage 指定" % ", ".join(avail))


def load_spec(a) -> dict:
    sid = pick_stage(a)
    p = os.path.join(HERE, sid + ".json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ 写入计划

def each_write(spec) -> List[Tuple[int, str, int]]:
    """展开成 [(va, kind, value)]，kind ∈ {qword, u32}。"""
    out = []
    for q in spec["qwords"]:
        for w in q.get("writes") or []:
            out.append((_u64(w["va"]), w.get("kind", "u32"), _u64(w["value"])))
    return out


def build_apply(spec) -> Tuple[List[str], list]:
    lines = []
    for va, kind, val in each_write(spec):
        if kind == "qword":
            lines.append(mls9txt.eq_line(va, val))
        else:
            lines.append(mls9txt.ws_line(va, val))
    return lines, sd.parse_ops(lines)


def build_restore(spec) -> Tuple[List[str], list]:
    lines = []
    for q in spec["qwords"]:
        for w in q.get("writes") or []:
            va, kind = _u64(w["va"]), w.get("kind", "u32")
            if kind == "qword":
                lines.append(mls9txt.eq_line(va, _u64(q["stock"])))
            else:
                shift = 32 if (va & 4) else 0
                lines.append(mls9txt.ws_line(va, (_u64(q["stock"]) >> shift) & 0xFFFFFFFF))
    return lines, sd.parse_ops(lines)


def _validate_ops(ops) -> None:
    sd.validate(ops)


# ------------------------------------------------------------------ 读取

def read_u32(c, va: int) -> int:
    """读 4 B：相机 dq 只吃 16 B 对齐地址，按 16 B 块读再切。"""
    base = va & ~0xF
    blk = mp._dq_bytes(c, base, 16)
    return struct.unpack_from("<I", blk, va - base)[0]


def read_u64(c, va: int) -> int:
    base = va & ~0xF
    blk = mp._dq_bytes(c, base, 16)
    return struct.unpack_from("<Q", blk, va - base)[0]


def point_state(spec) -> List[dict]:
    """把每个 qword 拆成它的写入点，逐点描述 stock/patch。"""
    out = []
    for q in spec["qwords"]:
        qva = _u64(q["va"])
        stock, patch = _u64(q["stock"]), _u64(q["patch"])
        for w in q.get("writes") or []:
            va, kind = _u64(w["va"]), w.get("kind", "u32")
            shift = 0 if kind == "qword" else (32 if (va & 4) else 0)
            width = 8 if kind == "qword" else 4
            mask = 0xFFFFFFFFFFFFFFFF if kind == "qword" else 0xFFFFFFFF
            out.append({
                "qva": qva, "va": va, "kind": kind, "width": width, "shift": shift,
                "mask": mask,
                "stock": (stock >> shift) & mask,
                "patch": (patch >> shift) & mask,
                "name": q.get("name", ""),
            })
    return out


def q_state(spec, pts, reader) -> str:
    """整模块状态：PATCHED / STOCK / PARTIAL / OTHER。"""
    states = []
    for p in pts:
        cur = reader(p["va"], p["width"])
        if cur == p["patch"]:
            states.append("PATCHED")
        elif cur == p["stock"]:
            states.append("STOCK")
        else:
            states.append("OTHER")
    if all(s == "PATCHED" for s in states):
        return "PATCHED"
    if all(s == "STOCK" for s in states):
        return "STOCK"
    if "OTHER" in states:
        return "OTHER"
    return "PARTIAL"


def verify_now(c, spec) -> Tuple[bool, List[str]]:
    pts = point_state(spec)
    problems = []
    for p in pts:
        cur = read_u64(c, p["va"]) if p["width"] == 8 else read_u32(c, p["va"])
        if cur != p["patch"]:
            problems.append("0x%09x(+%d) live=0x%0*x，期望 patch 0x%0*x"
                            % (p["va"], p["width"], p["width"] * 2, cur,
                               p["width"] * 2, p["patch"]))
    return (not problems), problems


# ------------------------------------------------------------------ 离线自检

def image_check(spec, img_dir: str = "") -> dict:
    """把每个写入点的预期 stock 与固件镜像逐字节比对；镜像缺失则跳过。"""
    out = {"checked": 0, "bad": [], "missing": [], "ranges": []}
    parts = {}
    for name, fn, base in IMAGES:
        p = _fwl.find_partition(fn)
        if p is None or not p.is_file():
            out["missing"].append(fn)
            continue
        buf = p.read_bytes()
        parts[name] = (base, buf)
        out["ranges"].append((name, str(p), base, len(buf)))
    for p in point_state(spec):
        want = p["stock"]
        hit = False
        for name, (base, buf) in parts.items():
            if base <= p["va"] and p["va"] + p["width"] <= base + len(buf):
                fmt = "<Q" if p["width"] == 8 else "<I"
                actual = struct.unpack_from(fmt, buf, p["va"] - base)[0]
                out["checked"] += 1
                if actual != want:
                    out["bad"].append("0x%09x(+%d) stock=0x%0*x != %s 镜像 0x%0*x"
                                      % (p["va"], p["width"], p["width"] * 2, want,
                                         name, p["width"] * 2, actual))
                hit = True
                break
        if not hit:
            out["missing"].append("0x%09x" % p["va"])
    return out


def cmd_selftest(a) -> int:
    spec = load_spec(a)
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
    pts = point_state(spec)
    chk(bool(qwords), "qwords 非空（%d 个 qword / %d 个写入点）" % (len(qwords), len(pts)))

    vas = [p["va"] for p in pts]
    chk(len(vas) == len(set(vas)), "写入点地址无重复（%d 条）" % len(vas))
    chk(len({_u64(q["va"]) for q in qwords}) == len(qwords), "qword 地址无重复")

    for p in pts:
        try:
            mls9txt.check_writable(p["va"], p["width"])
            chk((p["va"] & (p["width"] - 1)) == 0,
                "0x%09x(+%d) 可写且 %dB 对齐" % (p["va"], p["width"], p["width"]))
        except Exception as e:
            chk(False, "0x%09x(+%d) 可写校验失败：%s" % (p["va"], p["width"], e))
        chk(p["stock"] != p["patch"],
            "0x%09x(+%d) stock != patch（0x%0*x -> 0x%0*x）"
            % (p["va"], p["width"], p["width"] * 2, p["stock"], p["width"] * 2, p["patch"]))

    # 写宽自洽：qword 写的两半必须都被覆盖；u32 写的另一半不得被本组改
    for q in qwords:
        qva = _u64(q["va"])
        mode = q.get("write_mode")
        writes = q.get("writes") or []
        if mode == "qword":
            chk(len(writes) == 1 and _u64(writes[0]["va"]) == qva and writes[0]["kind"] == "qword",
                "qword 0x%09x 固化为单条 eq" % qva)
            stk, pat = _u64(q["stock"]), _u64(q["patch"])
            chk((stk >> 32) != (pat >> 32) and (stk & 0xFFFFFFFF) != (pat & 0xFFFFFFFF),
                "qword 0x%09x 两半都有改动（才允许整写）" % qva)
        else:
            chk(all(w.get("kind") != "qword" for w in writes),
                "0x%09x 走半字写（%d 条 ed），另一半字不动" % (qva, len(writes)))
            for w in writes:
                shift = 32 if (_u64(w["va"]) & 4) else 0
                mask = 0xFFFFFFFF << shift
                chk((_u64(q["patch"]) & mask) == (_u64(w["value"]) << shift),
                    "0x%09x 半字值与该 qword patch 的同一半一致" % _u64(w["va"]))
                other = (~mask) & 0xFFFFFFFFFFFFFFFF
                chk((_u64(q["patch"]) & other) == (_u64(q["stock"]) & other),
                    "0x%09x 未触及半字在 patch 里保持 stock 原值" % _u64(w["va"]))

    # 写计划过护栏
    for label, builder in (("apply", build_apply), ("restore", build_restore)):
        lines, ops = builder(spec)
        chk(len(ops) == len(pts), "%s eq/ed 条数 = 写入点数（%d）" % (label, len(ops)))
        try:
            _validate_ops(ops)
            chk(True, "%s 计划过护栏校验（%d 条）" % (label, len(ops)))
        except Exception as e:
            chk(False, "%s 计划校验失败：%s" % (label, e))

    # 固件镜像比对
    if not a.no_images:
        ic = image_check(spec)
        if ic["checked"]:
            chk(not ic["bad"],
                "固件镜像 stock 逐字节一致（比对 %d 处，不符 %d 处）%s"
                % (ic["checked"], len(ic["bad"]),
                   ("：" + "；".join(ic["bad"][:4])) if ic["bad"] else ""))
        else:
            print("  [SKIP] 无固件镜像可对照（%s）" % ", ".join(ic["missing"][:3]))

    # 与原始 edits.json 交叉核对
    src = (spec.get("provenance") or {}).get("source", "")
    if src:
        rel = src.split("（")[0].strip()
        p = os.path.join(os.path.dirname(os.path.dirname(HERE)), rel)
        if os.path.isfile(p):
            try:
                ed = json.load(open(p, encoding="utf-8"))
                edits = ed.get("edits", [])
                qby = {_u64(q["va"]): q for q in qwords}
                # edits 是「32 位半字」粒度；写入点是「写宽」粒度。核对必须按 qword 层：
                #   1) 每条 edit 的 expected 必须等于 spec qword stock 的同一半字
                #   2) 把本组所有 edit 的 patched 套到 stock 上，得到的 qword 必须等于
                #      把本组所有 writes 的 value 套到 stock 上得到的 qword（等价性检查）
                # 一一对应只要求「qword 集合」相等，不要求 edit 数 == 写入点数。
                bad_exp, bad_eq = [], []
                touched_q, expect_q = set(), {}
                for e in edits:
                    eva = int(e["va"], 16)
                    exp = int(e["expected"], 16)
                    pat = int(e["patched"], 16)
                    qva = eva & ~7
                    q = qby.get(qva)
                    if q is None:
                        bad_eq.append("0x%09x 不在 spec" % eva)
                        continue
                    shift = 32 if (eva & 4) else 0
                    m = 0xFFFFFFFF << shift
                    stk = (_u64(q["stock"]) & m) >> shift
                    if stk != exp:
                        bad_exp.append("0x%09x spec_stock_half=0x%X edits_expected=0x%X"
                                       % (eva, stk, exp))
                    cur = expect_q.get(qva, _u64(q["stock"]))
                    expect_q[qva] = (cur & ~m) | ((pat << shift) & m)
                    touched_q.add(qva)
                for qva, want in expect_q.items():
                    q = qby[qva]
                    eff = _u64(q["stock"])
                    for w in (q.get("writes") or []):
                        wva = _u64(w["va"])
                        if w.get("kind") == "qword":
                            eff = _u64(w["value"])
                        else:
                            sh = 32 if (wva & 4) else 0
                            mm = 0xFFFFFFFF << sh
                            eff = (eff & ~mm) | ((_u64(w["value"]) << sh) & mm)
                    if eff != want:
                        bad_eq.append("qword 0x%09x edits→0x%016x writes→0x%016x"
                                      % (qva, want, eff))
                chk(not bad_exp, "edits.json expected 与 spec stock 同半字一致%s"
                    % ("" if not bad_exp else "：" + "；".join(bad_exp[:4])))
                chk(not bad_eq, "edits 套入结果 == 写入点套入结果（按 qword）%s"
                    % ("" if not bad_eq else "：" + "；".join(bad_eq[:4])))
                chk(touched_q == {_u64(q["va"]) for q in qwords},
                    "edits 触及的 qword 集合 == spec qword 集合（%d / %d）"
                    % (len(touched_q), len(qwords)))
                chk(len(edits) >= len(pts),
                    "edits %d 处 ≥ 写入点 %d 处（半字归并）" % (len(edits), len(pts)))
            except Exception as e:
                chk(False, "edits.json 交叉核对异常：%s" % e)
        else:
            print("  [SKIP] 找不到源 edits.json：%s" % rel)

    print("结果：%s（OK %d / FAIL %d）" % ("PASS" if fail == 0 else "FAIL", ok, fail))
    return 0 if fail == 0 else 1


def cmd_export_txt(a) -> int:
    spec = load_spec(a)
    lines, _ = build_apply(spec)
    tag = spec["id"].upper()
    out_lines = ["echo %s-BEGIN" % tag] + lines + ["echo %s-END" % tag]
    if a.out:
        with open(a.out, "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(out_lines) + "\n")
        print("写出 %s（%d 条 eq/ed）" % (a.out, len(lines)))
    else:
        print("\n".join(out_lines))
    return 0


# ------------------------------------------------------------------ 串口

def _open_checked(a):
    c, port = mp._open_console(getattr(a, "port", None))
    sd._check_camera(c, port)
    return c, port


def _push_lines(c, ops, port):
    """逐条发送，遇到 shell 掉线自动重连。天然节流到 shell 处理速率。"""
    sent = 0
    for op in ops:
        try:
            sd._send(c, op.line)
            sent += 1
        except Exception:
            c, port = sd._reopen(c, port)
            sd._send(c, op.line)
            sent += 1
    return c, sent


def cmd_status(a) -> int:
    spec = load_spec(a)
    c, port = _open_checked(a)
    try:
        print("[%s] %s 状态（%s）" % (port, spec["id"], spec["name"]))
        pts = point_state(spec)
        counts = {"PATCHED": 0, "STOCK": 0, "OTHER": 0}
        for p in pts:
            cur = read_u64(c, p["va"]) if p["width"] == 8 else read_u32(c, p["va"])
            st = ("PATCHED" if cur == p["patch"] else
                  "STOCK" if cur == p["stock"] else "OTHER")
            counts[st] += 1
            if st != "STOCK" or a.verbose:
                print("  %-7s 0x%09x(+%d) live=0x%0*x  %s"
                      % (st, p["va"], p["width"], p["width"] * 2, cur, p["name"]))
        total = " | ".join("%s=%d" % (k, counts[k]) for k in ("PATCHED", "STOCK", "OTHER"))
        print("  合计：%s（共 %d 个写入点 / %d 个 qword）" % (total, len(pts), len(spec["qwords"])))
        print("  模块状态：%s" % q_state(spec, pts, lambda va, w: read_u64(c, va) if w == 8 else read_u32(c, va)))
        return 0 if counts["OTHER"] == 0 else 1
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_apply(a) -> int:
    spec = load_spec(a)
    lines, ops = build_apply(spec)
    _validate_ops(ops)
    if a.dry_run:
        print("[DRY-RUN] %s apply：%d 条" % (spec["id"], len(ops)))
        for ln in lines:
            print("  " + ln)
        return 0

    c, port = _open_checked(a)
    try:
        print("[%s] 预检 %s（%d qword / %d 写入点）..."
              % (port, spec["id"], len(spec["qwords"]), len(point_state(spec))))
        pts = point_state(spec)
        bad = []
        for p in pts:
            cur = read_u64(c, p["va"]) if p["width"] == 8 else read_u32(c, p["va"])
            if cur not in (p["stock"], p["patch"]):
                bad.append("0x%09x(+%d) live=0x%0*x（非 stock 0x%0*x 也非 patch 0x%0*x）"
                           % (p["va"], p["width"], p["width"] * 2, cur,
                              p["width"] * 2, p["stock"], p["width"] * 2, p["patch"]))
        if bad:
            print("  [ABORT] 预检未通过，未写任何字节：")
            for x in bad:
                print("    " + x)
            return 2

        c, sent = _push_lines(c, ops, port)
        print("  %d 条已发出，回读校验..." % sent)
        okv, problems = verify_now(c, spec)
        if not okv:
            print("  [FAIL] 回读不符：")
            for p in problems:
                print("    " + p)
            return 1
        print("  [OK] %s 写入并回读校验通过！" % spec["id"])
        print("  [NEXT] 拔 USB 线 → 切换一次照片风格（强制 R2Y/LTM/ISP 重载）→ 拍对照样张")
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_verify(a) -> int:
    spec = load_spec(a)
    c, port = _open_checked(a)
    try:
        okv, problems = verify_now(c, spec)
        if not okv:
            print("[%s] [FAIL] %s 校验失败：" % (port, spec["id"]))
            for p in problems:
                print("  " + p)
            return 1
        print("[%s] [OK] %s 全部已就位且校验一致（%d 写入点）"
              % (port, spec["id"], len(point_state(spec))))
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_restore(a) -> int:
    spec = load_spec(a)
    lines, ops = build_restore(spec)
    _validate_ops(ops)
    if a.dry_run:
        print("[DRY-RUN] %s restore：%d 条" % (spec["id"], len(ops)))
        for ln in lines:
            print("  " + ln)
        return 0

    c, port = _open_checked(a)
    try:
        c, sent = _push_lines(c, ops, port)
        print("[%s] restore 已发 %d 条，回读校验..." % (port, sent))
        problems = []
        for p in point_state(spec):
            cur = read_u64(c, p["va"]) if p["width"] == 8 else read_u32(c, p["va"])
            if cur != p["stock"]:
                problems.append("0x%09x(+%d) live=0x%0*x != stock 0x%0*x"
                                % (p["va"], p["width"], p["width"] * 2, cur,
                                   p["width"] * 2, p["stock"]))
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


def cmd_list(a) -> int:
    root = os.path.dirname(HERE)
    print("%-22s %-6s %-6s %-8s %s" % ("stage", "qword", "write", "mode", "name"))
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d)
        if not os.path.isdir(p) or not d.startswith("still_"):
            continue
        for jp in sorted(glob.glob(os.path.join(p, "*.json"))):
            try:
                spec = json.load(open(jp, encoding="utf-8"))
            except Exception:
                continue
            if "qwords" not in spec:
                continue
            modes = sorted({q.get("write_mode", "?") for q in spec["qwords"]})
            print("%-22s %-6d %-6d %-8s %s"
                  % (spec["id"], len(spec["qwords"]), len(each_write(spec)),
                     "/".join(modes), spec.get("name", "")[:40]))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="静态画质已实拍模块工具（DC-S9 / FW 0210，RAM-only）")
    ap.add_argument("--stage", default=None, help="模块 id（目录内只有一个时自动识别）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("selftest", help="离线自检")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--no-images", action="store_true")
    p.set_defaults(fn=cmd_selftest)

    p = sub.add_parser("export-txt", help="导出纯文本 eq/ed 脚本")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--out", default=None)
    p.set_defaults(fn=cmd_export_txt)

    p = sub.add_parser("status", help="查看真机状态")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--port", default=None)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("apply", help="写入并回读校验")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_apply)

    p = sub.add_parser("verify", help="回读校验")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--port", default=None)
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("restore", help="还原至原厂")
    p.add_argument("--stage", dest="stage", default=argparse.SUPPRESS)
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_restore)

    p = sub.add_parser("list", help="列出已归档静态模块")
    p.set_defaults(fn=cmd_list)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
