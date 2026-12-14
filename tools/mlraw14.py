#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mlraw14.py - DC-S9 (MC8259 FW 0210) 14bit RAW 静态输出槽位替换工具 (S14_raw14bit_photo, 100% RAM-only)

原理 (docs/34 5.2, Route A 槽位替换):
  ISPPM still raw-bit 决策函数 0x11C83A4A0 中, 位深枚举写入 [x19+0x18]。
  S9 原厂走 nibble==3 (12bit) 路径: 0x11C83A8B8 movz w0,#2 -> 改 movz w0,#3 (枚举表 0x11E074D70: 2=12BIT, 3=14BIT)。
  主路径兜底 0x11C83A5B8 同步补。菜单/psm 完全不碰, 原 RAW 档直出 14bit。
  100% RAM-only: 断电/拔电池 5 秒即回归原厂 12bit。

验收协议 (docs/32, 三验缺一不可):
  1. exiftool BitsPerSample == 14
  2. 直方图 16384 台阶量化 (防 12bit 补零标 14)
  3. 文件大小 +17% (6000x4000 约 36MB vs 30MB)
  不过关 -> FAIL_RAW_14_METADATA_ONLY (再攻 sensor mode 分支 0x11c83a5f4/0x11c83a810/0x11c83a938)。

用法:
  python tools/mlraw14.py selftest
  python tools/mlraw14.py status   [--port COM3]
  python tools/mlraw14.py install  [--port COM3]
  python tools/mlraw14.py restore  [--port COM3]
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlprores as mp  # noqa: E402

P06_BASE = 0x11C336000

# (name, va_4aligned, stock_u32, patch_u32, stock_asm, patch_asm)
# movz w0,#2 = 0x52800040 ; movz w0,#3 = 0x52800060
# v2 (2026-12-12): 真机实测 v1 两点 (movz 2->3) 无效 -> FAIL_RAW_14_METADATA_ONLY。
# 逆向结论: 决策源是 EEPROM 0x10F818B00/B02 nibble (1=8 2=10 3=12 4=14 5=16bit),
# nibble==3 分支跳 12bit handler。EEPROM 禁写 (铁律一), 改用纯 RAM 分支重定向:
#   b.eq 12bit_handler -> b.eq 14bit_handler (写 0xE=14 到真实位深字段 [x19+0x14]/[x19+8])
SITES = [
    # nibble0(0x10F818B00)==3 的 b.eq: 原跳 0x11C83A810(12bit) 改跳 0x11C83A968(14bit, str 0xE -> [x19+0x14])
    ("RawBit_br_b00_12to14", 0x11C83A5DC, 0x540011A0, 0x54001C60,
     "b.eq #0x11c83a810", "b.eq #0x11c83a968"),
    # nibble0(0x10F818B02)==3 的 b.eq: 原 0x11C83A670 跳 0x11C83A948(12bit) 改跳 0x11C83A958(14bit, str 0xE -> [x19+8])
    ("RawBit_br_b02_12to14", 0x11C83A670, 0x540016C0, 0x54001740,
     "b.eq #0x11c83a948", "b.eq #0x11c83a958"),
    # v2b (2026-12-12 二轮): EEPROM 表实测全 0, nibble 分支不走; 真正生效的是硬编码默认 0xC=12。
    # 主 still 路径: 0x11C83A584 mov w0,#1 ; 0x11C83A588 mov w1,#0xC ; stp -> [x19+0x10]=1,[x19+0x14]=12
    #   -> 改 mov w1,#0xE (14): [x19+0x14] 即位深字段
    ("RawBit_def_main",  0x11C83A588, 0x52800181, 0x528001C1, "mov w1, #0xc", "mov w1, #0xe"),
    # 0x11C83A8E0 路径 ([x23+4]==0xA): 0x11C83A90C mov w0,#0xC str [x19+0x14] -> 0xE
    ("RawBit_def_e0path", 0x11C83A90C, 0x52800180, 0x528001C0, "mov w0, #0xc", "mov w0, #0xe"),
    # 0x11C83A6C8 路径 (0x11CB9E640==0): csel w0,w0(0x10),w1(0xC) str [x19+8] -> w1 改 0xE
    ("RawBit_def_csel",  0x11C83A6D8, 0x52800181, 0x528001C1, "mov w1, #0xc", "mov w1, #0xe"),
    # v1 遗留两点 (枚举字段 [x19+0x18] 2->3): 保留无害, 兼容已装机状态
    ("RawBit_nib3_12to14",  0x11C83A8B8, 0x52800040, 0x52800060, "mov w0, #2", "mov w0, #3"),
    ("RawBit_main_12to14", 0x11C83A5B8, 0x52800040, 0x52800060, "mov w0, #2", "mov w0, #3"),
]


# v3 (2026-12-12, docs/36): sRawBitInfo 是调试镜像 (H1 证实), 真源头是位深决策函数 0x11C84E230。
# 其 EEPROM 覆盖层读取 (u16 @0x10F818B12, 实测全 0) 后 and w1,w1,#0xf; 改 movz w1,#4
# -> 低 4 位枚举强制 4 -> cmp #4 相等 -> 全链返回 14bit。单点, 100% RAM-only。
SITES_V3 = [
    ("StillBitDepth_gate_movz4", 0x11C84E24C, 0x12000C21, 0x52800081,
     "and w1, w1, #0xf", "mov w1, #4"),
]


def _load_p06():
    import fw_locate as _fwl
    p06_path = str(_fwl.require_partition("p06"))
    with open(p06_path, "rb") as f:
        return p06_path, f.read()


def _build_qword_plan(p06):
    """Merge 4-byte patches into 8-byte aligned qword writes (preserving untouched halves)."""
    by_qva = {}
    for name, va, stk_w, pat_w, s_asm, p_asm in SITES:
        off = va - P06_BASE
        assert 0 <= off <= len(p06) - 8, f"{name}: VA out of range"
        stk_q = struct.unpack_from("<Q", p06, off & ~7)[0]
        sh = (off & 7) * 8
        assert ((stk_q >> sh) & 0xFFFFFFFF) == stk_w, f"{name}: stock word mismatch in image"
        pat_q = (stk_q & ~(0xFFFFFFFF << sh)) | (pat_w << sh)
        qva = P06_BASE + (off & ~7)
        by_qva.setdefault(qva, [stk_q, pat_q, []])
        by_qva[qva][2].append(name)
    return [(qva, tuple(v)) for qva, v in sorted(by_qva.items())]


def cmd_selftest(args=None):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    p06_path, p06 = _load_p06()
    print(f"[*] Verifying against {os.path.basename(p06_path)}")
    for name, va, stk_w, pat_w, s_asm, p_asm in SITES:
        off = va - P06_BASE
        img_w = struct.unpack_from("<I", p06, off)[0]
        assert img_w == stk_w, f"{name}: image 0x{img_w:08x} != stock 0x{stk_w:08x}"
        o_ins = list(md.disasm(struct.pack("<I", stk_w), va))
        p_ins = list(md.disasm(struct.pack("<I", pat_w), va))
        assert len(o_ins) == 1 and len(p_ins) == 1
        o_txt = f"{o_ins[0].mnemonic} {o_ins[0].op_str}".strip()
        p_txt = f"{p_ins[0].mnemonic} {p_ins[0].op_str}".strip()
        assert o_txt == s_asm and p_txt == p_asm, f"{name}: {o_txt!r}/{p_txt!r}"
        print(f"  [OK] {name:20s} @0x{va:x}: {o_txt:12s} -> {p_txt}")
    qplan = _build_qword_plan(p06)
    for qva, (stk_q, pat_q, names) in qplan:
        print(f"  qword @0x{qva:x}: 0x{stk_q:016x} -> 0x{pat_q:016x} ({', '.join(names)})")
    print(f"SELFTEST PASS! ({len(SITES)} insns across {len(qplan)} aligned qwords)")
    return 0


def _check_camera(c, port):
    mp._cmd(c, "", 0.4)
    ver = mp._cmd(c, "version", 0.8)
    if "DC-S9" not in ver or "0210" not in ver:
        raise RuntimeError(f"Camera identity check failed on {port}: {ver!r}")


def cmd_status(args):
    _, p06 = _load_p06()
    qplan = _build_qword_plan(p06)
    c, port = mp._open_console(args.port)
    try:
        _check_camera(c, port)
        n_pat = n_stk = n_oth = 0
        for qva, (stk_q, pat_q, names) in qplan:
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if cur_q == pat_q:
                st = "PATCHED"; n_pat += 1
            elif cur_q == stk_q:
                st = "STOCK"; n_stk += 1
            else:
                st = "OTHER"; n_oth += 1
            print(f"  0x{qva:x} = 0x{cur_q:016x} [{st:7s}]  {', '.join(names)}")
        print(f"Summary ({port}): PATCHED={n_pat} STOCK={n_stk} OTHER={n_oth}")
    finally:
        c.close()
    return 0


def cmd_install(args):
    _, p06 = _load_p06()
    qplan = _build_qword_plan(p06)
    c, port = mp._open_console(args.port)
    try:
        _check_camera(c, port)
        written = 0
        for qva, (stk_q, pat_q, names) in qplan:
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if cur_q not in (stk_q, pat_q):
                raise RuntimeError(f"Preflight mismatch @0x{qva:x} ({names}): live=0x{cur_q:016x}, stock=0x{stk_q:016x}")
            if cur_q == pat_q:
                print(f"  [SKIP] 0x{qva:x} already PATCHED ({', '.join(names)})")
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", pat_q))
            rb = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if rb != pat_q:
                raise RuntimeError(f"Readback mismatch @0x{qva:x}")
            print(f"  [SET ] 0x{qva:x} -> 0x{pat_q:016x} ({', '.join(names)})")
            written += 1
        print(f"[{port}] mlraw14 INSTALLED & VERIFIED ({written} qwords, 100% RAM-only).")
        print("NEXT: 单张低连拍拍 RAW -> exiftool BitsPerSample / 直方图 16384 台阶 / 文件大小三验 (docs/32 协议)。")
    finally:
        c.close()
    return 0


def cmd_restore(args):
    _, p06 = _load_p06()
    qplan = _build_qword_plan(p06)
    c, port = mp._open_console(args.port)
    try:
        _check_camera(c, port)
        restored = 0
        for qva, (stk_q, pat_q, names) in qplan:
            cur_q = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if cur_q == stk_q:
                continue
            mp._eq_bytes(c, qva, struct.pack("<Q", stk_q))
            rb = struct.unpack("<Q", mp._dq_bytes(c, qva, 8))[0]
            if rb != stk_q:
                raise RuntimeError(f"Restore mismatch @0x{qva:x}")
            print(f"  [REST] 0x{qva:x} -> STOCK ({', '.join(names)})")
            restored += 1
        print(f"[{port}] mlraw14 RESTORED TO STOCK ({restored} qwords).")
    finally:
        c.close()
    return 0


def main():
    ap = argparse.ArgumentParser(description="DC-S9 FW0210 14bit RAW slot patch (S14, RAM-only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("selftest"); p.set_defaults(fn=cmd_selftest)
    p = sub.add_parser("status"); p.add_argument("--port", default=None); p.set_defaults(fn=cmd_status)
    p = sub.add_parser("install"); p.add_argument("--port", default=None); p.set_defaults(fn=cmd_install)
    p = sub.add_parser("restore"); p.add_argument("--port", default=None); p.set_defaults(fn=cmd_restore)
    for sp in sub.choices.values():
        sp.add_argument("--profile", default="v3", choices=["v2b", "v3"],
                        help="v3=0x11C84E24C 单点 (docs/36, 默认); v2b=旧 7 点 (docs/35, 已证无效, 仅留档)")
    args = ap.parse_args()
    global SITES
    SITES = SITES_V3 if args.profile == "v3" else SITES
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
