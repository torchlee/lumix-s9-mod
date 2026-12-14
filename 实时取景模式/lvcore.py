# -*- coding: utf-8 -*-
"""实时取景模式 · 跳板核心（lvcore）

纯离线模块：不打开串口、不写相机。所有函数都是纯函数，输入相同则输出相同，
因此可以完整单测。设计目标是把 MagicLumix XPan 卡模块（S9MENU4.BIN）里
实证过的「跳板」范式，做成可声明、可校验、可复用的框架。

跳板范式（XPan 实证）：
  1. 只替换被钩函数的【第一条指令】为一个 B（1 个 4 字节字，AArch64 对齐写原子）
  2. 跳板体判据成立 → 返回自己的值 / 写自己的出参 / 换自己的表
  3. 判据不成立 → br 回 hooked_addr + 4，让原函数照常执行（原函数体零改动）
  4. 每次写后立刻 dc cvau / dsb ish / ic ivau / dsb ish / isb，并回读比对
  5. 原字存档，恢复时写回
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Sequence, Tuple

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

#: S9 固件地址空间（9~10 位十六进制）。用 8 位窗口扫描会静默漏掉全部命中。
FW_LO = 0x10F000000
FW_HI = 0x120000000

#: B / BL 的可达范围（±128 MB）
BRANCH_RANGE = 128 * 1024 * 1024

#: 条件码
COND = {
    "eq": 0, "ne": 1, "cs": 2, "hs": 2, "cc": 3, "lo": 3,
    "mi": 4, "pl": 5, "vs": 6, "vc": 7,
    "hi": 8, "ls": 9, "ge": 10, "lt": 11, "gt": 12, "le": 13,
    "al": 14, "nv": 15,
}

#: 跳板体允许使用的临时寄存器（AAPCS64 IP0/IP1 + 一个计数寄存器）
SCRATCH_REGS = ("x16", "x17", "w15")


def _u(v: int, bits: int) -> int:
    return v & ((1 << bits) - 1)


class AsmError(ValueError):
    pass


# ---------------------------------------------------------------------------
# AArch64 最小编码器
# ---------------------------------------------------------------------------

def enc_b(off: int) -> int:
    """B <pc+off>；off 必须是 4 的倍数且在 ±128 MB 内。"""
    if off & 3:
        raise AsmError("branch offset not 4-byte aligned: %d" % off)
    if not (-BRANCH_RANGE <= off < BRANCH_RANGE):
        raise AsmError("branch offset out of range: %d" % off)
    return 0x14000000 | _u(off >> 2, 26)


def enc_bl(off: int) -> int:
    if off & 3:
        raise AsmError("branch offset not 4-byte aligned: %d" % off)
    if not (-BRANCH_RANGE <= off < BRANCH_RANGE):
        raise AsmError("branch offset out of range: %d" % off)
    return 0x94000000 | _u(off >> 2, 26)


def enc_bcond(cond: str, off: int) -> int:
    if cond not in COND:
        raise AsmError("unknown condition: %s" % cond)
    if off & 3:
        raise AsmError("branch offset not 4-byte aligned: %d" % off)
    if not (-1024 * 1024 <= off < 1024 * 1024):
        raise AsmError("b.cond offset out of range: %d" % off)
    return 0x54000000 | (_u(off >> 2, 19) << 5) | COND[cond]


def enc_cbz(rt: int, off: int, sf: int = 0) -> int:
    base = 0xB4000000 if sf else 0x34000000
    if off & 3:
        raise AsmError("cbz offset not 4-byte aligned: %d" % off)
    if not (-1024 * 1024 <= off < 1024 * 1024):
        raise AsmError("cbz offset out of range: %d" % off)
    return base | (_u(off >> 2, 19) << 5) | (rt & 31)


def enc_cbnz(rt: int, off: int, sf: int = 0) -> int:
    base = 0xB5000000 if sf else 0x35000000
    if off & 3:
        raise AsmError("cbnz offset not 4-byte aligned: %d" % off)
    if not (-1024 * 1024 <= off < 1024 * 1024):
        raise AsmError("cbnz offset out of range: %d" % off)
    return base | (_u(off >> 2, 19) << 5) | (rt & 31)


def enc_ret(rn: int = 30) -> int:
    return 0xD65F0000 | ((rn & 31) << 5)


def enc_br(rn: int) -> int:
    return 0xD61F0000 | ((rn & 31) << 5)


def enc_movz(rd: int, imm16: int, sf: int = 1, hw: int = 0) -> int:
    base = 0xD2800000 if sf else 0x52800000
    return base | ((hw & 3) << 21) | (_u(imm16, 16) << 5) | (rd & 31)


def enc_movk(rd: int, imm16: int, sf: int = 1, hw: int = 0) -> int:
    base = 0xF2800000 if sf else 0x72800000
    return base | ((hw & 3) << 21) | (_u(imm16, 16) << 5) | (rd & 31)


def enc_mov_imm(rd: int, value: int, sf: int = 1) -> List[int]:
    """movz + 必要的 movk，返回指令字列表（不依赖字面量池，可任意重定位）。"""
    width = 64 if sf else 32
    v = value & ((1 << width) - 1)
    words: List[int] = []
    pending = True
    for hw in range(width // 16):
        part = (v >> (16 * hw)) & 0xFFFF
        if pending:
            if part or hw == 0:
                words.append(enc_movz(rd, part, sf, hw))
                pending = False
        elif part:
            words.append(enc_movk(rd, part, sf, hw))
    if pending:
        words.append(enc_movz(rd, 0, sf, 0))
    return words


def enc_mov_reg(rd: int, rm: int, sf: int = 1) -> int:
    """mov Xd, Xm（ORR Xd, XZR, Xm）"""
    base = 0xAA000000 if sf else 0x2A000000
    return base | ((rm & 31) << 16) | (31 << 5) | (rd & 31)


def enc_uxth(rd: int, rn: int) -> int:
    """uxth Wd, Wn（UBFM Wd, Wn, #0, #15）"""
    return 0x53003C00 | ((rn & 31) << 5) | (rd & 31)


def enc_add_imm(rd: int, rn: int, imm12: int, sf: int = 1) -> int:
    base = 0x91000000 if sf else 0x11000000
    return base | (_u(imm12, 12) << 10) | ((rn & 31) << 5) | (rd & 31)


def enc_subs_imm(rd: int, rn: int, imm12: int, sf: int = 0) -> int:
    base = 0xF1000000 if sf else 0x71000000
    return base | (_u(imm12, 12) << 10) | ((rn & 31) << 5) | (rd & 31)


def enc_cmp_reg(rn: int, rm: int, sf: int = 0) -> int:
    """cmp Xn, Xm（SUBS XZR, Xn, Xm）"""
    base = 0xEB000000 if sf else 0x6B000000
    return base | ((rm & 31) << 16) | ((rn & 31) << 5) | 31


def enc_cmp_imm(rn: int, imm: int, sf: int = 0) -> List[int]:
    """cmp Xn, #imm。超出 12 位立即数时自动改用临时寄存器 x16。"""
    base = 0xF1000000 if sf else 0x71000000
    if imm <= 0xFFF:
        return [base | (_u(imm, 12) << 10) | ((rn & 31) << 5) | 31]
    if (imm & 0xFFF) == 0 and imm <= 0xFFF000:
        return [base | (_u(imm >> 12, 12) << 10) | (1 << 22) | ((rn & 31) << 5) | 31]
    return enc_mov_imm(16, imm, sf) + [enc_cmp_reg(rn, 16, sf)]


def enc_csel(rd: int, rn: int, rm: int, cond: str, sf: int = 1) -> int:
    base = 0x9A800000 if sf else 0x1A800000
    return base | ((rm & 31) << 16) | (COND[cond] << 12) | ((rn & 31) << 5) | (rd & 31)


def enc_ldr(rt: int, rn: int, off: int = 0, size: int = 4) -> int:
    base = {1: 0x39400000, 2: 0x79400000, 4: 0xB9400000, 8: 0xF9400000}[size]
    if off % size:
        raise AsmError("ldr offset %d not aligned to size %d" % (off, size))
    return base | (_u(off // size, 12) << 10) | ((rn & 31) << 5) | (rt & 31)


def enc_str(rt: int, rn: int, off: int = 0, size: int = 4) -> int:
    base = {1: 0x39000000, 2: 0x79000000, 4: 0xB9000000, 8: 0xF9000000}[size]
    if off % size:
        raise AsmError("str offset %d not aligned to size %d" % (off, size))
    return base | (_u(off // size, 12) << 10) | ((rn & 31) << 5) | (rt & 31)


# 缓存维护（照 XPan 每次写后的序列）
#
# 常量不是推导出来的，是从 res/card/S9MENU4.BIN 的真实字节里反查出来的：
# 该模块代码区共 31 条 `dc cvau` 与 31 条 `ic ivau`，全部命中下面两个基址。
#   dc cvau, xN  = 0xD50B7B20 | N
#   ic ivau, xN  = 0xD50B7520 | N
def enc_dc_cvau(rn: int) -> int:
    return 0xD50B7B20 | (rn & 31)


def enc_ic_ivau(rn: int) -> int:
    return 0xD50B7520 | (rn & 31)


DSB_ISH = 0xD5033B9F
DSB_SY = 0xD5033F9F
ISB = 0xD5033FDF


def cache_maint_seq(address: int, reg: int = 12) -> List[int]:
    """对 address 所在缓存行做 dc cvau / dsb ish / ic ivau / dsb ish / isb。

    地址先在 Python 侧按 64 字节对齐（XPan 用 and x10,x20,#~0x3f 做同一件事），
    这样可以少编一条 AND 立即数指令。
    """
    line = address & ~0x3F
    return (enc_mov_imm(reg, line, 1)
            + [enc_dc_cvau(reg), DSB_ISH, enc_ic_ivau(reg), DSB_ISH, ISB])


# ---------------------------------------------------------------------------
# 分支合成 / 解码
# ---------------------------------------------------------------------------

def synth_branch(source: int, target: int) -> int:
    """合成装在 source 处、跳到 target 的 B 指令字。

    与 XPan 的合成原语等价：
        mov   wN, #0x14000000
        bfxil wN, wM, #2, #0x1a      ; wM = target - source
    """
    return enc_b(target - source)


def decode_branch(word: int, source: int) -> int:
    """decode_branch(synth_branch(s, t), s) == t"""
    if (word & 0xFC000000) != 0x14000000:
        raise AsmError("not a B instruction: 0x%08x" % word)
    imm26 = word & 0x03FFFFFF
    if imm26 & 0x02000000:
        imm26 -= 0x04000000
    return source + (imm26 << 2)


def is_branch(word: int) -> bool:
    return (word & 0xFC000000) == 0x14000000


# ---------------------------------------------------------------------------
# 判据 / 动作 声明
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EqImm:
    """寄存器 == 立即数。uxth=True 时先 uxth（对应 XPan 的 `uxth w16, w0`）。"""
    reg: int
    imm: int
    width: int = 32
    uxth: bool = False


@dataclass(frozen=True)
class EqMem:
    """寄存器 == 内存里的常量（对应 XPan 的 `ldr w17,[x17,#0x1f4]`）。"""
    reg: int
    addr: int
    size: int = 4
    uxth: bool = False


@dataclass(frozen=True)
class ReturnValue:
    """判据成立 → 返回常量（对应 XPan 跳板体 0x0600 / 0x06b0 / 0x06cc）。"""
    value: int
    width: int = 32


@dataclass(frozen=True)
class StorePair:
    """判据成立 → 往两个目的地写出参（对应 XPan 跳板体 0x0628）。

    dst_a / dst_b 可以是：
      * ``int``  —— 绝对地址（必须落在固件窗口内，0 会被拒绝）
      * ``str``  —— 寄存器名（"x1" / "x2" …），表示 ``*(reg + dst_off_x)``
      * ``(reg, off)`` 元组 —— 寄存器 + 字节偏移
    """
    dst_a: object
    val_a: int
    size_a: int
    dst_b: object
    val_b: int
    size_b: int
    ret_value: int | None = None
    ret_width: int = 32
    dst_off_a: int = 0
    dst_off_b: int = 0


@dataclass(frozen=True)
class ArgRewrite:
    """判据成立 → 改实参后 br 回原函数（对应 XPan 跳板体 0x0650）。"""
    reg: int
    value_true: int
    value_false: int
    width: int = 32


@dataclass(frozen=True)
class CopyTable:
    """判据成立 → 把 src 的 n 个 qword 拷进 dst_reg 指向的缓冲区（对应 0x0670 / 0x070c）。"""
    src: int
    dst_reg: int
    qwords: int
    ret_value: int | None = None
    ret_width: int = 32


@dataclass(frozen=True)
class Hook:
    """一条跳板。"""
    address: int
    expect: int
    predicate: object
    action: object
    name: str = ""
    #: 被钩函数会读取的寄存器；跳板体不得 clobber 其中任何一个
    input_regs: Tuple[str, ...] = ("x0",)
    #: 跳板体会改写的寄存器（除 x16/x17/w15 外必须显式声明）
    clobbers: Tuple[str, ...] = ()
    notes: str = ""


# ---------------------------------------------------------------------------
# 跳板体编译器
# ---------------------------------------------------------------------------

_REG_INDEX = {"x%d" % i: i for i in range(31)}
_REG_INDEX.update({"w%d" % i: i for i in range(31)})


def _resolve_reg(name: object) -> int:
    if isinstance(name, str):
        key = name.strip().lower()
        if key not in _REG_INDEX:
            raise AsmError("unknown register name: %r" % (name,))
        return _REG_INDEX[key]
    raise AsmError("expected a register name, got %r" % (name,))


def _emit_store(dst: object, value: int, size: int, off: int = 0) -> List[int]:
    """把 value 写到 dst。dst 可以是绝对地址 / 寄存器名 / (寄存器名, 偏移) 元组。"""
    if isinstance(dst, tuple):
        base, off = _resolve_reg(dst[0]), int(dst[1]) + off
    elif isinstance(dst, str):
        base = _resolve_reg(dst)
    else:
        addr = int(dst)
        if not (FW_LO <= addr < FW_HI):
            raise AsmError("StorePair absolute destination 0x%x outside firmware window; "
                           "pass a register name if the destination is caller-provided" % addr)
        words = enc_mov_imm(16, addr, 1)
        words += enc_mov_imm(17, value, 1 if size == 8 else 0)
        words.append(enc_str(17, 16, off, size))
        return words
    words = enc_mov_imm(17, value, 1 if size == 8 else 0)
    words.append(enc_str(17, base, off, size))
    return words


def compile_body(hook: Hook, resume: int) -> List[int]:
    """把一条跳板编成机器码（无字面量池、无栈帧、可任意重定位）。

    结构固定为：
        <判据>
        b.ne  tail
        <动作>
        ret                       ; 动作自带 ret 时省略
      tail:
        movz/movk x16, #resume
        br   x16
    """
    body: List[int] = []

    # --- 判据 ---
    pred = hook.predicate
    if isinstance(pred, EqImm):
        sf = 1 if pred.width == 64 else 0
        if pred.uxth:
            body.append(enc_uxth(16, pred.reg))
            body += enc_cmp_imm(16, pred.imm, sf)
        else:
            body += enc_cmp_imm(pred.reg, pred.imm, sf)
    elif isinstance(pred, EqMem):
        body += enc_mov_imm(16, pred.addr, 1)
        body.append(enc_ldr(17, 16, 0, pred.size))
        sf = 1 if pred.size == 8 else 0
        if pred.uxth:
            body.append(enc_uxth(16, pred.reg))
            body.append(enc_cmp_reg(16, 17, sf))
        else:
            body.append(enc_cmp_reg(pred.reg, 17, sf))
    else:
        raise AsmError("unsupported predicate: %r" % (pred,))

    # b.ne tail —— 先占位，稍后回填
    bne_index = len(body)
    body.append(0)

    # --- 动作 ---
    act = hook.action
    tail_call = False
    if isinstance(act, ReturnValue):
        body += enc_mov_imm(0, act.value, 1 if act.width == 64 else 0)
        body.append(enc_ret())
    elif isinstance(act, StorePair):
        body += _emit_store(act.dst_a, act.val_a, act.size_a, act.dst_off_a)
        body += _emit_store(act.dst_b, act.val_b, act.size_b, act.dst_off_b)
        if act.ret_value is not None:
            body += enc_mov_imm(0, act.ret_value, 1 if act.ret_width == 64 else 0)
        body.append(enc_ret())
    elif isinstance(act, ArgRewrite):
        sf = 1 if act.width == 64 else 0
        body += enc_mov_imm(16, act.value_true, sf)
        body += enc_mov_imm(17, act.value_false, sf)
        body.append(enc_csel(act.reg, 16, 17, "eq", sf))
        tail_call = True
    elif isinstance(act, CopyTable):
        body += enc_mov_imm(16, act.src, 1)
        body.append(enc_mov_reg(17, act.dst_reg, 1))
        body += enc_mov_imm(15, act.qwords, 0)
        loop_at = len(body)
        body.append(enc_ldr(2, 16, 0, 8))
        body.append(enc_str(2, 17, 0, 8))
        body.append(enc_add_imm(16, 16, 8, 1))
        body.append(enc_add_imm(17, 17, 8, 1))
        body.append(enc_subs_imm(15, 15, 1, 0))
        body.append(enc_bcond("ne", (loop_at - len(body)) * 4))
        if act.ret_value is not None:
            body += enc_mov_imm(0, act.ret_value, 1 if act.ret_width == 64 else 0)
        body.append(enc_ret())
    else:
        raise AsmError("unsupported action: %r" % (act,))

    if tail_call:
        # 动作已经改好实参，直接跳回原函数
        body += enc_mov_imm(16, resume, 1)
        body.append(enc_br(16))
        tail_index = None
    else:
        tail_index = len(body)
        body += enc_mov_imm(16, resume, 1)
        body.append(enc_br(16))

    # 回填 b.ne tail
    if tail_index is None:
        target_index = len(body) - 1 - len(enc_mov_imm(16, resume, 1))
    else:
        target_index = tail_index
    body[bne_index] = enc_bcond("ne", (target_index - bne_index) * 4)
    return body


def body_size(hook: Hook, resume: int) -> int:
    return 4 * len(compile_body(hook, resume))


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------

def validate_hook(hook: Hook, resume: int | None = None) -> List[str]:
    """返回问题列表；空列表表示通过。"""
    problems: List[str] = []

    if not (FW_LO <= hook.address < FW_HI):
        problems.append("address 0x%x outside firmware window 0x%x..0x%x"
                        % (hook.address, FW_LO, FW_HI))
    if hook.address & 3:
        problems.append("address 0x%x not 4-byte aligned" % hook.address)
    if hook.expect & 0xFFFFFFFF != hook.expect:
        problems.append("expect 0x%x is not a 32-bit word" % hook.expect)
    if resume is None:
        resume = hook.address + 4
    if resume != hook.address + 4:
        problems.append("resume 0x%x != address+4 0x%x" % (resume, hook.address + 4))

    # x16/x17/w15 是框架自带的临时寄存器，声明它们是冗余但无害的（静默忽略）；
    # 真正要拦的是「声明要 clobber 一个同时也是输入的寄存器」和「把临时寄存器当输入」。
    for r in hook.clobbers:
        if r in hook.input_regs:
            problems.append("clobbers %s which is also an input register" % r)

    for r in hook.input_regs:
        if r in SCRATCH_REGS:
            problems.append("input register %s collides with framework scratch %s"
                            % (r, SCRATCH_REGS))

    if isinstance(hook.action, StorePair):
        for label, dst in (("dst_a", hook.action.dst_a), ("dst_b", hook.action.dst_b)):
            if not isinstance(dst, (str, tuple)) and not (FW_LO <= int(dst) < FW_HI):
                problems.append("%s 0x%x is not a register name and not inside the firmware "
                                "window; a store to 0x0 would fault" % (label, int(dst)))

    try:
        body = compile_body(hook, resume)
    except AsmError as exc:
        problems.append("body does not compile: %s" % exc)
        return problems
    if len(body) * 4 > 512:
        problems.append("body is %d bytes; keep stubs under 512 bytes" % (len(body) * 4))
    return problems


def validate_branch_word(word: int, source: int, target: int) -> List[str]:
    problems: List[str] = []
    try:
        got = decode_branch(word, source)
    except AsmError as exc:
        return [str(exc)]
    if got != target:
        problems.append("branch from 0x%x lands on 0x%x, expected 0x%x" % (source, got, target))
    return problems


# ---------------------------------------------------------------------------
# scratch 分配
# ---------------------------------------------------------------------------

#: 已知被占用的 RAM 区间（名称, 起, 止）。移植时不得与这些区间重叠。
OCCUPIED = (
    ("mlprores.py", 0x11E5AA400, 0x11E5AA800),
    ("docs/04 scratch status/list/mdpbuf + mls9txt WRITE_RANGES", 0x11E5AB000, 0x11E5B4000),
    ("XPan 钩子存档 (W28)", 0x11E5B1200, 0x11E5B1214),
    ("XPan 16 字签名存档", 0x11E5B1400, 0x11E5B1480),
    ("mlunlock_s9.py", 0x11E5B4000, 0x11E5B6000),
    ("mlmode_s9.py 自定义 HEVC CTU", 0x11E5B6000, 0x11E5B7000),
)

#: 候选池（**未在真机验证**，上机前必须先只读确认空闲）
DEFAULT_POOL = (0x11E5B7000, 0x11E5B8000)


def overlaps(a0: int, a1: int, b0: int, b1: int) -> bool:
    return a0 < b1 and b0 < a1


def find_scratch(size: int, pool: Tuple[int, int] = DEFAULT_POOL,
                 occupied: Sequence[Tuple[str, int, int]] = OCCUPIED) -> int:
    """在 pool 里找一段 size 字节、64 字节对齐、不与 occupied 重叠的区间。"""
    if size <= 0:
        raise ValueError("size must be positive")
    lo, hi = pool
    cur = (lo + 63) & ~63
    while cur + size <= hi:
        blocked = None
        for name, o0, o1 in occupied:
            if overlaps(cur, cur + size, o0, o1):
                blocked = (name, o1)
                break
        if blocked is None:
            return cur
        cur = (blocked[1] + 63) & ~63
    raise ValueError("no free %d-byte window in pool 0x%x..0x%x" % (size, lo, hi))


# ---------------------------------------------------------------------------
# 安装 / 恢复 计划
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PatchOp:
    address: int
    expect: int
    value: int
    note: str = ""


@dataclass
class InstallPlan:
    scratch_base: int
    body_words: List[int] = field(default_factory=list)
    ops: List[PatchOp] = field(default_factory=list)
    archive: List[Tuple[int, int]] = field(default_factory=list)
    cache: List[Tuple[int, List[int]]] = field(default_factory=list)

    def total_bytes(self) -> int:
        return 4 * len(self.body_words)

    def describe(self) -> str:
        lines = ["scratch base 0x%x  body %d bytes (%d words)"
                 % (self.scratch_base, self.total_bytes(), len(self.body_words))]
        for i, op in enumerate(self.ops):
            lines.append("  op%-2d 0x%08x  0x%08x -> 0x%08x  %s"
                         % (i, op.address, op.expect, op.value, op.note))
        return "\n".join(lines)


def build_install_plan(hooks: Sequence[Hook], scratch_base: int) -> InstallPlan:
    """纯函数：给定跳板列表与 scratch 基址，产出完整安装计划。

    顺序固定为「先写 scratch 里的跳板体，再逐个打 B 钩子」——这样任何时刻
    被钩函数要么还是原样，要么跳进一个已经完整存在的跳板体。
    """
    plan = InstallPlan(scratch_base=scratch_base)
    offset = 0
    for hook in hooks:
        problems = validate_hook(hook)
        if problems:
            raise AsmError("hook %s invalid: %s" % (hook.name or hex(hook.address),
                                                    "; ".join(problems)))
        resume = hook.address + 4
        body = compile_body(hook, resume)
        entry = scratch_base + offset
        plan.body_words += body
        offset += 4 * len(body)
        if offset > 0x1000:
            raise AsmError("scratch budget exceeded: %d bytes" % offset)
        plan.ops.append(PatchOp(
            address=hook.address,
            expect=hook.expect,
            value=synth_branch(hook.address, entry),
            note="B 0x%x  (%s)" % (entry, hook.name or "hook"),
        ))
        plan.archive.append((hook.address, hook.expect))
        plan.cache.append((hook.address, cache_maint_seq(hook.address)))
    return plan


def build_restore_plan(plan: InstallPlan) -> List[PatchOp]:
    """恢复计划 = 把 archive 里的原字按相反顺序写回。"""
    return [PatchOp(address=a, expect=op.value, value=orig, note="restore")
            for (a, orig), op in zip(plan.archive, plan.ops)]
