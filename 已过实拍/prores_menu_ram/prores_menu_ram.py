#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prores_menu_ram.py —— 机内 RAM 版「ProRes 菜单追加 + All-Intra 一同解锁」独立模块（DC-S9 / FW 0210）

来源：BSE 仓库 plugins/registry.json 的 prores_add / alli_menu 两个插件
（见 prores_add.json / alli_add.json 的 provenance）。本模块只依赖 lumix-s9-mod 自己的
tools/（mlconsole / mlprores / mls9txt / s9direct），不依赖 BSE 仓库任何文件。

两个目标
--------
prores  ProRes 菜单追加
        原厂「录制文件格式」Slot 0 表在 0x10F9FEF20（P05），内容 3 项 + 结束项：
        0x0004000B(MP4 Lite) / 0x00040005 / 0x00040006 / 0x0000FFFF。
        整段复制到 RAM scratch 0x11E5B5F00，在结束项之前**追加**第 4 项 ProRes(0x00040009)，
        再把 10 个指向原表的指针改指新表 —— 槽 0 仍是 MP4 Lite，ProRes 与它并存。
        另含 3 个尺寸 / Bank 闸门（与 mlunlock_s9 的三个 gate 同址同值，可叠加）。
        与 mlunlock_s9 的 prores_fmt_slot 的区别：后者是**原地替换**（0x0004000B → 0x00040009，
        会把 MP4 Lite 顶掉）；本模块是**追加**。

alli    All-Intra 菜单
        原厂菜单表 0x10FA00FB0（P05，142 行 × 12 B）整段复制到 RAM scratch 0x11E5B4000，
        追加 43 行 All-Intra（与 mlunlock_s9.ALLI_APPEND_ROWS 相同），再把 2 个指针
        （0x11C44BA70 / 0x11C93F298）改指新表；另含 2 个 All-Intra 速率门禁
        （cmp w0,#799 → cmp w0,#4095）。
        **这张表、这两个指针、这两个门禁与本仓 s9direct install --pack menu|daily 用的是同一套**
        （mls9txt.menu_table_blob() 与提取出的表逐字节一致），所以 apply 幂等；
        反过来 restore --target alli 会把 menu 包一并撤掉（默认 restore 只动 prores）。

子命令
------
    selftest            离线自检（地址护栏 / 规格自洽 / 表结构 / 可选固件镜像比对 / 交叉核对）
    status              读 qword + blob，报告 STOCK / PATCHED / OTHER
    apply               预检 → 写表 → 写 gates → 最后切 pointers → 回读校验（默认两目标）
    unlock              = apply --target both（一同解锁）
    verify              回读校验（默认两目标）
    restore             指针先复原 → gates 复原 → 表清零（默认只还原 prores）

铁律：100% RAM-only（断电即复原）；写前必须 _check_camera（DC-S9 + FW 0210）；
预检发现任何 qword 既不是 stock 也不是 patch、或表区既非全 0 也非本表，就中止，不写任何字节。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
import time
from typing import Dict, List, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))


def _find_tools_dir() -> str:
    """向上回溯找 tools/（兼容 base 版与 已过实拍/ 下的归档版）。"""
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

import mlprores as mp      # noqa: E402  串口命令封装（_open_console / _cmd / _dq_bytes）
import mls9txt             # noqa: E402  地址护栏（check_writable / eq_line / menu_table_blob）
import s9direct as sd      # noqa: E402  稳定直连注入器（validate / _push_ops / _check_camera）

# 目标定义：spec / bin / 原厂表地址 / 说明
TARGETS: Dict[str, dict] = {
    "prores": {"spec": "prores_add.json", "bin": "prores_add_blob.bin",
               "label": "ProRes 菜单追加", "stock_table": 0x10F9FEF20,
               "expect": {"qwords": 13, "gates": 3, "ptrs": 10, "blob": 80}},
    "alli": {"spec": "alli_add.json", "bin": "alli_menu_table.bin",
             "label": "All-Intra 菜单", "stock_table": 0x10FA00FB0,
             "expect": {"qwords": 4, "gates": 2, "ptrs": 2, "blob": 2240}},
}
TARGET_ORDER = ["prores", "alli"]

# 固件镜像（可选自检用）：(分区名, 文件名, 加载基址)
IMAGES = [
    ("P05", "分区05_主程序_program.bin", 0x10F925E00),
    ("P06", "分区06_压缩主程序LZ4解压_compress_pr_unpacked.bin", 0x11C336000),
    ("P09", "分区09_启动后3副本_postboot3_r.bin", 0x11ECF6000),
]
DEFAULT_IMG_DIR = "D:/DSH/work/magiclumix/20_固件数据_FIRMWARE"

MENU_STOCK_ROWS = 142          # 原厂菜单表行数
MENU_ROW = 12                  # 每行 12 B：<III (qid, 6, freq)
MENU_TERM = 0x0000FFFF         # 表尾终止行首 qword


# ------------------------------------------------------------------ 规格

def _u64(v) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def target_names(a) -> List[str]:
    t = getattr(a, "target", "both") or "both"
    if t == "both":
        return list(TARGET_ORDER)
    return [t]


def load_spec(name: str) -> dict:
    with open(os.path.join(HERE, TARGETS[name]["spec"]), encoding="utf-8") as f:
        return json.load(f)


def load_targets(names: List[str]) -> List[Tuple[str, dict]]:
    return [(n, load_spec(n)) for n in names]


def split_qwords(spec) -> Tuple[List[dict], List[dict]]:
    """按 patch 值把 qword 分成 gates 与 pointers：patch == blob VA 的是指针。"""
    blob_va = _u64(spec["blobs"][0]["va"])
    gates, ptrs = [], []
    for q in spec["qwords"]:
        (ptrs if _u64(q["patch"]) == blob_va else gates).append(q)
    return gates, ptrs


def blob_bytes(spec) -> bytes:
    return bytes.fromhex(spec["blobs"][0]["data_hex"])


def _table_lines(spec) -> List[str]:
    b = spec["blobs"][0]
    bva = _u64(b["va"])
    data = blob_bytes(spec)
    return [mls9txt.eq_line(bva + off, struct.unpack_from("<Q", data, off)[0])
            for off in range(0, len(data), 8)]


def _gate_lines(spec, patch: bool) -> List[str]:
    gates, _ = split_qwords(spec)
    key = "patch" if patch else "stock"
    return [mls9txt.eq_line(_u64(q["va"]), _u64(q[key])) for q in gates]


def _ptr_lines(spec, patch: bool) -> List[str]:
    _, ptrs = split_qwords(spec)
    key = "patch" if patch else "stock"
    return [mls9txt.eq_line(_u64(q["va"]), _u64(q[key])) for q in ptrs]


def _zero_lines(spec) -> List[str]:
    b = spec["blobs"][0]
    bva = _u64(b["va"])
    return [mls9txt.eq_line(bva + off, 0) for off in range(0, int(b["len"]), 8)]


def build_apply(pairs) -> Tuple[List[str], list]:
    """写入顺序：全部表 → 全部 gates → 全部 pointers（指针最后切：相机随时可能重读表）。"""
    lines: List[str] = []
    for _, spec in pairs:
        lines += _table_lines(spec)
    for _, spec in pairs:
        lines += _gate_lines(spec, True)
    for _, spec in pairs:
        lines += _ptr_lines(spec, True)
    return lines, sd.parse_ops(lines)


def build_restore(pairs, zero_blob: bool = True) -> Tuple[List[str], list]:
    """还原顺序：全部 pointers → 全部 gates → 表清零（指针先复原，绝不让指针指向被清空的表）。"""
    lines: List[str] = []
    for _, spec in pairs:
        lines += _ptr_lines(spec, False)
    for _, spec in pairs:
        lines += _gate_lines(spec, False)
    if zero_blob:
        for _, spec in pairs:
            lines += _zero_lines(spec)
    return lines, sd.parse_ops(lines)


def plan_summary(pairs) -> str:
    parts = []
    for name, spec in pairs:
        gates, ptrs = split_qwords(spec)
        b = spec["blobs"][0]
        parts.append("%s：表 %d B(%d 条) → gates %d → pointers %d"
                     % (name, int(b["len"]), int(b["len"]) // 8, len(gates), len(ptrs)))
    return "；".join(parts)


# ------------------------------------------------------------------ 读取

def read_u64(c, va: int) -> int:
    """读一个 8 B qword。相机 dq 只吃 16 B 对齐地址，所以按 16 B 块读再切。"""
    base = va & ~0xF
    blk = mp._dq_bytes(c, base, 16)
    return struct.unpack_from("<Q", blk, va - base)[0]


def blob_state(c, spec, full: bool = True) -> Tuple[str, str]:
    """返回 (BLOB_OK | ZERO | OTHER, 说明)。full=False 时只抽样首/中/尾三个 16 B 窗口。"""
    b = spec["blobs"][0]
    bva, blen = _u64(b["va"]), int(b["len"])
    want = blob_bytes(spec)
    if full:
        cur = mp._dq_bytes(c, bva, blen)
        if cur == want:
            return "BLOB_OK", "%d/%d B 与规格一致" % (blen, blen)
        if not any(cur):
            return "ZERO", "全 0（未打）"
        n_bad = sum(1 for i in range(0, blen, 8) if cur[i:i + 8] != want[i:i + 8])
        return "OTHER", "%d/%d 个 qword 与规格不符" % (n_bad, blen // 8)
    offs = sorted({0, (blen // 2) & ~0xF, (blen - 16) & ~0xF})
    wins = [(o, mp._dq_bytes(c, bva + o, 16)) for o in offs]
    bad = [o for o, d in wins if d != want[o:o + 16]]
    if bad:
        return "OTHER", "抽样窗口 0x%x 起与规格不符" % bad[0]
    if all(not any(d) for _, d in wins):
        return "ZERO", "抽样 %d 个窗口全 0（未打）" % len(wins)
    return "BLOB_OK", "抽样 %d 个窗口与规格一致" % len(wins)


def q_state(q: dict, cur: int) -> str:
    if cur == _u64(q["patch"]):
        return "PATCHED"
    if cur == _u64(q["stock"]):
        return "STOCK"
    return "OTHER"


def verify_now(c, spec, full: bool = True) -> Tuple[bool, List[str]]:
    """回读：qword 必须全 PATCHED，表必须与规格一致（full=False 时表只抽样）。"""
    problems: List[str] = []
    for q in spec["qwords"]:
        va = _u64(q["va"])
        cur = read_u64(c, va)
        if q_state(q, cur) != "PATCHED":
            problems.append("0x%09x %-20s 读到 0x%016x，期望 patch 0x%016x"
                            % (va, q.get("name", ""), cur, _u64(q["patch"])))
    st, detail = blob_state(c, spec, full=full)
    if st != "BLOB_OK":
        problems.append("表 0x%09x：%s" % (_u64(spec["blobs"][0]["va"]), detail))
    return (not problems), problems


# ------------------------------------------------------------------ 离线自检

def image_check(spec, img_dir: str) -> dict:
    """可选：把 stock 值与固件镜像逐字节比对；镜像缺失则跳过。"""
    out = {"checked": 0, "bad": [], "missing": [], "ranges": []}
    if not img_dir or not os.path.isdir(img_dir):
        out["missing"].append(img_dir or "(未指定)")
        return out
    for name, fn, base in IMAGES:
        p = os.path.join(img_dir, fn)
        if not os.path.isfile(p):
            out["missing"].append(fn)
            continue
        out["ranges"].append((name, p, base, os.path.getsize(p)))
    for q in spec["qwords"]:
        va = _u64(q["va"])
        for name, p, base, size in out["ranges"]:
            if base <= va and va + 8 <= base + size:
                with open(p, "rb") as f:
                    f.seek(va - base)
                    got = struct.unpack("<Q", f.read(8))[0]
                out["checked"] += 1
                if got != _u64(q["stock"]):
                    out["bad"].append("0x%09x(%s) 镜像 0x%016x != stock 0x%016x"
                                      % (va, name, got, _u64(q["stock"])))
                break
        else:
            out["bad"].append("0x%09x 不在任何镜像区间" % va)
    return out


def _img_bytes(ranges, va: int, n: int):
    for name, p, base, size in ranges:
        if base <= va and va + n <= base + size:
            with open(p, "rb") as f:
                f.seek(va - base)
                return name, f.read(n)
    return None, None


def check_prores_table(data: bytes, ranges) -> Tuple[List[str], List[str]]:
    oks, fails = [], []
    recs = [struct.unpack_from("<Q", data, off)[0] for off in range(0, len(data), 16)]
    if recs[0] == 0x0004000B:
        oks.append("槽 0 = 0x0004000B（MP4 Lite 保留）")
    else:
        fails.append("槽 0 = 0x%08X，期望 0x0004000B（MP4 Lite）" % recs[0])
    if recs[3] == 0x00040009:
        oks.append("第 4 项 = 0x00040009（ProRes 追加）")
    else:
        fails.append("第 4 项 = 0x%08X，期望 0x00040009" % recs[3])
    if recs[4] == 0x0000FFFF:
        oks.append("结束项 0x0000FFFF 在位")
    else:
        fails.append("结束项 = 0x%08X，期望 0x0000FFFF" % recs[4])
    if ranges:
        name, raw = _img_bytes(ranges, TARGETS["prores"]["stock_table"], 64)
        if raw:
            stock = [struct.unpack_from("<Q", raw, o)[0] for o in range(0, 64, 16)]
            want = [0x0004000B, 0x00040005, 0x00040006, 0x0000FFFF]
            if stock[:4] == want:
                oks.append("原厂格式表 0x%09x（%s）= %s"
                           % (TARGETS["prores"]["stock_table"], name,
                              " / ".join("0x%08X" % r for r in stock[:4])))
            else:
                fails.append("原厂格式表 0x%09x = %s，期望 %s"
                             % (TARGETS["prores"]["stock_table"],
                                ["0x%08X" % r for r in stock[:4]],
                                ["0x%08X" % w for w in want]))
            if data[:48] == raw[:48]:
                oks.append("新表前 3 项与原厂表逐字节一致（追加式，不顶掉 MP4 Lite）")
            else:
                fails.append("新表前 3 项与原厂表不一致")
    return oks, fails


def check_alli_table(data: bytes, ranges) -> Tuple[List[str], List[str]]:
    oks, fails = [], []
    n_rows = len(data) // MENU_ROW
    rows = [struct.unpack_from("<III", data, i * MENU_ROW) for i in range(n_rows)]
    term_idx = [i for i, r in enumerate(rows) if r[0] == MENU_TERM]
    if not term_idx:
        fails.append("表里找不到终止行 0x%04X" % MENU_TERM)
        return oks, fails
    ti = term_idx[0]
    added = ti - MENU_STOCK_ROWS
    oks.append("行数：原厂 %d + 追加 %d + 终止行 = %d 行（%d B）"
               % (MENU_STOCK_ROWS, added, ti + 1, len(data)))
    if added == 43:
        oks.append("追加 43 行 All-Intra（与 mlunlock_s9.ALLI_APPEND_ROWS 数量一致）")
    else:
        fails.append("追加行数 %d，期望 43" % added)
    if any(rows[i][0] == 0 and rows[i][1] == 0 and rows[i][2] == 0
           for i in range(MENU_STOCK_ROWS, ti)):
        fails.append("追加区里有全 0 行")
    else:
        oks.append("追加区 %d 行均非空" % added)
    if len(data) % 16 == 0:
        oks.append("表长 %d B 16 B 对齐（%d 个 dq 槽）" % (len(data), len(data) // 16))
    else:
        fails.append("表长 %d B 不是 16 B 对齐" % len(data))
    if ranges:
        name, raw = _img_bytes(ranges, TARGETS["alli"]["stock_table"],
                              MENU_STOCK_ROWS * MENU_ROW + 4)
        if raw:
            if data[:MENU_STOCK_ROWS * MENU_ROW] == raw[:MENU_STOCK_ROWS * MENU_ROW]:
                oks.append("前 %d 行与原厂菜单表 0x%09x（%s）逐字节一致"
                           % (MENU_STOCK_ROWS, TARGETS["alli"]["stock_table"], name))
            else:
                fails.append("前 %d 行与原厂菜单表不一致" % MENU_STOCK_ROWS)
            term = struct.unpack_from("<I", raw, MENU_STOCK_ROWS * MENU_ROW)[0]
            if term == MENU_TERM:
                oks.append("原厂表尾终止项 0x%04X 在位" % MENU_TERM)
            else:
                fails.append("原厂表尾终止项 = 0x%08X" % term)
    # 与本仓 menu 包交叉核对（防漂移）：mls9txt.menu_table_blob() 必须逐字节一致
    try:
        ref = mls9txt.menu_table_blob()
        if ref == data:
            oks.append("与 mls9txt.menu_table_blob()（S9_MENU 包）逐字节一致")
        else:
            fails.append("与 mls9txt.menu_table_blob() 不一致：本模块 %d B / 本仓 %d B"
                         % (len(data), len(ref)))
    except Exception as e:
        oks.append("[SKIP] 交叉核对 mls9txt.menu_table_blob() 不可用：%s" % e)
    return oks, fails


def cmd_selftest(a) -> int:
    names = target_names(a)
    pairs = load_targets(names)
    oks: List[str] = []
    fails: List[str] = []

    def chk(ok: bool, msg: str) -> None:
        (oks if ok else fails).append(("  [OK]   " if ok else "  [FAIL] ") + msg)

    ranges = []
    if a.no_images:
        oks.append("  [SKIP] 固件镜像比对（--no-images）")
    else:
        ic0 = image_check(pairs[0][1], a.images_dir)
        ranges = ic0["ranges"]
        if ic0["missing"]:
            oks.append("  [SKIP] 固件镜像缺失：%s" % ", ".join(ic0["missing"]))

    seen_va: Dict[int, str] = {}
    blob_ranges: List[Tuple[int, int, str]] = []

    for name, spec in pairs:
        exp = TARGETS[name]["expect"]
        blob = spec["blobs"][0]
        bva, blen = _u64(blob["va"]), int(blob["len"])
        data = blob_bytes(spec)
        gates, ptrs = split_qwords(spec)
        oks.append("  ---- %s（%s）----" % (name, TARGETS[name]["label"]))

        chk(len(spec["qwords"]) == exp["qwords"],
            "qword 数量 %d（期望 %d）" % (len(spec["qwords"]), exp["qwords"]))
        chk(len(gates) == exp["gates"] and len(ptrs) == exp["ptrs"],
            "拆分 gates=%d / pointers=%d（期望 %d / %d）"
            % (len(gates), len(ptrs), exp["gates"], exp["ptrs"]))
        chk(len(data) == blen == exp["blob"],
            "表长度 %d B（规格 %d，期望 %d）" % (len(data), blen, exp["blob"]))
        chk(blen % 8 == 0, "表长度 8 B 对齐")

        bin_path = os.path.join(HERE, TARGETS[name]["bin"])
        try:
            with open(bin_path, "rb") as f:
                raw = f.read()
            chk(raw == data, "%s 与 data_hex 逐字节一致" % TARGETS[name]["bin"])
            chk(hashlib.sha256(raw).hexdigest() == blob.get("sha256"),
                "表 sha256 与规格一致（%s…）" % str(blob.get("sha256"))[:16])
        except OSError as e:
            fails.append("  [FAIL] 读不到 %s：%s" % (bin_path, e))

        o2, f2 = (check_prores_table if name == "prores" else check_alli_table)(data, ranges)
        oks += ["  [OK]   " + x for x in o2]
        fails += ["  [FAIL] " + x for x in f2]

        for q in spec["qwords"]:
            va = _u64(q["va"])
            if va in seen_va:
                fails.append("  [FAIL] 0x%09x 在 %s 与 %s 两个目标里重复" % (va, seen_va[va], name))
            seen_va[va] = name
            try:
                rng = mls9txt.check_writable(va, 8)
                chk((va & 7) == 0, "0x%09x 可写区间=%s，8B 对齐" % (va, rng))
            except Exception as e:
                fails.append("  [FAIL] 0x%09x 不可写：%s" % (va, e))
        try:
            for off in range(0, blen, 8):
                mls9txt.check_writable(bva + off, 8)
            oks.append("  [OK]   表 0x%09x..0x%09x 全部可写" % (bva, bva + blen - 1))
        except Exception as e:
            fails.append("  [FAIL] 表区不可写：%s" % e)
        blob_ranges.append((bva, bva + blen, name))

        stock_tbl = TARGETS[name]["stock_table"]
        for q in ptrs:
            chk(_u64(q["stock"]) == stock_tbl and _u64(q["patch"]) == bva,
                "指针 0x%09x：0x%09x → 0x%09x" % (_u64(q["va"]), _u64(q["stock"]), bva))

        _, ops = build_apply([(name, spec)])
        try:
            sd.validate(ops)
            oks.append("  [OK]   apply 计划过 s9direct.validate（%d 条写）" % len(ops))
        except SystemExit as e:
            fails.append("  [FAIL] apply validate：%s" % e)
        _, rops = build_restore([(name, spec)])
        try:
            sd.validate(rops)
            oks.append("  [OK]   restore 计划过 s9direct.validate（%d 条写）" % len(rops))
        except SystemExit as e:
            fails.append("  [FAIL] restore validate：%s" % e)

        if ranges:
            ic = image_check(spec, a.images_dir)
            if ic["checked"]:
                chk(not ic["bad"], "%d 个 stock 值与镜像一致（比对 %d 处）"
                    % (len(spec["qwords"]), ic["checked"]))
                for b in ic["bad"]:
                    fails.append("  [FAIL] " + b)

    # 跨目标冲突护栏
    if len(pairs) > 1:
        oks.append("  ---- 跨目标护栏 ----")
        for i in range(len(blob_ranges)):
            for j in range(i + 1, len(blob_ranges)):
                lo1, hi1, n1 = blob_ranges[i]
                lo2, hi2, n2 = blob_ranges[j]
                chk(hi1 <= lo2 or hi2 <= lo1,
                    "表区不重叠：%s 0x%09x..0x%09x vs %s 0x%09x..0x%09x"
                    % (n1, lo1, hi1 - 1, n2, lo2, hi2 - 1))
        _, ops = build_apply(pairs)
        try:
            sd.validate(ops)
            oks.append("  [OK]   合并 apply 计划过 validate（%d 条写：%s）"
                       % (len(ops), plan_summary(pairs)))
        except SystemExit as e:
            fails.append("  [FAIL] 合并 apply validate：%s" % e)
        _, rops = build_restore(pairs)
        try:
            sd.validate(rops)
            oks.append("  [OK]   合并 restore 计划过 validate（%d 条写）" % len(rops))
        except SystemExit as e:
            fails.append("  [FAIL] 合并 restore validate：%s" % e)

    print("=== prores_menu_ram selftest（%s）===" % " + ".join(names))
    for line in oks:
        print(line)
    for line in fails:
        print(line)
    print("结果：%s（OK %d / FAIL %d）" % ("PASS" if not fails else "FAIL", len(oks), len(fails)))
    return 0 if not fails else 1


# ------------------------------------------------------------------ 上机命令

def _open_checked(a):
    c, port = sd._open(a.port)
    sd._check_camera(c, port)
    return c, port


def cmd_status(a) -> int:
    pairs = load_targets(target_names(a))
    c, port = _open_checked(a)
    try:
        print("=== prores_menu_ram status (%s) ===" % port)
        rc = 0
        for name, spec in pairs:
            print("  ---- %s ----" % TARGETS[name]["label"])
            n_pat = n_stk = n_oth = 0
            for q in spec["qwords"]:
                va = _u64(q["va"])
                cur = read_u64(c, va)
                st = q_state(q, cur)
                n_pat += st == "PATCHED"
                n_stk += st == "STOCK"
                n_oth += st == "OTHER"
                print("  [%-7s] 0x%09x = 0x%016x  (%s)"
                      % (st, va, cur, q.get("name", "")))
            bst, detail = blob_state(c, spec, full=not a.quick)
            print("  [%-7s] 表 0x%09x（%d B）：%s"
                  % (bst, _u64(spec["blobs"][0]["va"]), int(spec["blobs"][0]["len"]), detail))
            print("  PATCHED=%d  STOCK=%d  OTHER=%d  表=%s" % (n_pat, n_stk, n_oth, bst))
            nq = len(spec["qwords"])
            if n_pat == nq and bst == "BLOB_OK":
                print("  结论：已生效")
            elif n_stk == nq and bst == "ZERO":
                print("  结论：未打（干净）")
            else:
                print("  结论：部分 / 异常状态，先看上面逐条再决定 apply 还是 restore")
                rc = 1
        return rc
    finally:
        try:
            c.close()
        except Exception:
            pass


def _preflight(c, pairs) -> List[str]:
    bad: List[str] = []
    for name, spec in pairs:
        for q in spec["qwords"]:
            va = _u64(q["va"])
            cur = read_u64(c, va)
            if q_state(q, cur) == "OTHER":
                bad.append("[%s] 0x%09x = 0x%016x（期望 stock 0x%016x 或 patch 0x%016x）"
                           % (name, va, cur, _u64(q["stock"]), _u64(q["patch"])))
        st, detail = blob_state(c, spec, full=False)
        if st == "OTHER":
            bad.append("[%s] 表 0x%09x 非全 0 且不是本模块的表：%s"
                       % (name, _u64(spec["blobs"][0]["va"]), detail))
    return bad


def cmd_apply(a) -> int:
    pairs = load_targets(target_names(a))
    lines, ops = build_apply(pairs)
    sd.validate(ops)
    est = len(ops) / sd.CMDS_PER_SEC
    label = " + ".join(TARGETS[n]["label"] for n, _ in pairs)
    if a.dry_run:
        print("[DRY-RUN] prores_menu_ram apply（%s）：%d 条写，预计 %.0f 秒（不含回读）"
              % (label, len(ops), est))
        for ln in lines:
            print("  " + ln)
        print("\n顺序：%s" % plan_summary(pairs))
        return 0

    c, port = _open_checked(a)
    try:
        print("[%s] prores_menu_ram apply（%s）" % (port, label))
        bad = _preflight(c, pairs)
        if bad:
            print("  [ABORT] 预检失败，未写入任何字节：")
            for b in bad:
                print("    " + b)
            return 2
        print("  预检通过（qword 均 stock/patch，表区全 0 或已是本表）")
        print("  %d 条写，预计 %.0f 秒" % (len(ops), est))
        t0 = time.time()
        c, sent = sd._push_ops(c, ops, port, print)
        print("  %d 条已发出，用时 %.1fs" % (sent, time.time() - t0))
        print("  回读校验（全量读表，All-Intra 表约需 100 秒）...")
        ok_all = True
        for name, spec in pairs:
            ok, problems = verify_now(c, spec, full=not a.quick)
            if ok:
                print("  [OK] %s：%d 个 qword 全部 PATCHED，表 %s"
                      % (name, len(spec["qwords"]),
                         "逐字节一致" if not a.quick else "抽样一致"))
            else:
                ok_all = False
                print("  [FAIL] %s 回读不符：" % name)
                for p in problems:
                    print("    " + p)
        if not ok_all:
            return 1
        print("[%s] 已生效（100%% RAM，断电即复原）" % port)
        print("提示：在相机菜单里切一次录制文件格式 / 录制质量（或退出重进菜单），让 UI 重读表。")
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_verify(a) -> int:
    pairs = load_targets(target_names(a))
    c, port = _open_checked(a)
    try:
        print("=== prores_menu_ram verify (%s) ===" % port)
        rc = 0
        for name, spec in pairs:
            ok, problems = verify_now(c, spec, full=not a.quick)
            if ok:
                print("  [OK] %s：%d 个 qword 全部 PATCHED，表 %s"
                      % (name, len(spec["qwords"]),
                         "逐字节一致" if not a.quick else "抽样一致"))
            else:
                rc = 1
                print("  [FAIL] %s：%d 项不符：" % (name, len(problems)))
                for p in problems:
                    print("    " + p)
        return rc
    finally:
        try:
            c.close()
        except Exception:
            pass


def cmd_restore(a) -> int:
    names = target_names(a)
    pairs = load_targets(names)
    if "alli" in names:
        print("[警告] alli 目标与本仓 s9direct install --pack menu|daily 用的是同一张表、"
              "同两个指针、同两个门禁；还原它会把 menu 包一并撤掉。")
    lines, ops = build_restore(pairs, zero_blob=not a.keep_blob)
    sd.validate(ops)
    label = " + ".join(TARGETS[n]["label"] for n, _ in pairs)
    if a.dry_run:
        print("[DRY-RUN] prores_menu_ram restore（%s）：%d 条写" % (label, len(ops)))
        for ln in lines:
            print("  " + ln)
        print("\n顺序：全部 pointers → 全部 gates → %s"
              % ("表清零" if not a.keep_blob else "表保留（--keep-blob）"))
        return 0

    c, port = _open_checked(a)
    try:
        print("[%s] prores_menu_ram restore（%s）" % (port, label))
        c, sent = sd._push_ops(c, ops, port, print)
        print("  %d 条已发出" % sent)
        problems: List[str] = []
        for name, spec in pairs:
            for q in spec["qwords"]:
                va = _u64(q["va"])
                cur = read_u64(c, va)
                if q_state(q, cur) != "STOCK":
                    problems.append("[%s] 0x%09x 读到 0x%016x，期望 stock 0x%016x"
                                    % (name, va, cur, _u64(q["stock"])))
            if not a.keep_blob:
                st, detail = blob_state(c, spec, full=False)
                if st != "ZERO":
                    problems.append("[%s] 表 0x%09x 未清零：%s"
                                    % (name, _u64(spec["blobs"][0]["va"]), detail))
        if problems:
            print("  [FAIL] 还原回读不符：")
            for p in problems:
                print("    " + p)
            return 1
        print("  [OK] 全部 qword 回到 stock%s"
              % ("，表已清零" if not a.keep_blob else "，表保留"))
        return 0
    finally:
        try:
            c.close()
        except Exception:
            pass


# ------------------------------------------------------------------ 入口

def _add_target(p, default: str) -> None:
    p.add_argument("--target", choices=["prores", "alli", "both"], default=default,
                   help="操作哪个目标（默认 %s）" % default)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="prores_menu_ram —— 机内 RAM 版「ProRes 菜单追加 + All-Intra 一同解锁」"
                    "（DC-S9 / FW 0210）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("selftest", help="离线自检")
    p.add_argument("--images-dir", default=DEFAULT_IMG_DIR)
    p.add_argument("--no-images", action="store_true", help="跳过固件镜像比对")
    _add_target(p, "both")
    p.set_defaults(fn=cmd_selftest)

    p = sub.add_parser("status", help="读 qword + 表的当前状态")
    p.add_argument("--port", default=None)
    p.add_argument("--quick", action="store_true", help="表只抽样读（省时间）")
    _add_target(p, "both")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("apply", help="预检 → 写表 → gates → 最后切 pointers → 校验")
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--quick", action="store_true", help="回读时表只抽样读")
    _add_target(p, "both")
    p.set_defaults(fn=cmd_apply)

    p = sub.add_parser("unlock", help="ProRes + All-Intra 一同解锁（= apply --target both）")
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--quick", action="store_true", help="回读时表只抽样读")
    p.set_defaults(fn=cmd_apply, target="both")

    p = sub.add_parser("verify", help="回读校验")
    p.add_argument("--port", default=None)
    p.add_argument("--quick", action="store_true", help="表只抽样读")
    _add_target(p, "both")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("restore", help="指针先复原 → gates → 表清零（默认只还原 prores）")
    p.add_argument("--port", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--keep-blob", action="store_true", help="保留 RAM 里的表")
    _add_target(p, "prores")
    p.set_defaults(fn=cmd_restore)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
