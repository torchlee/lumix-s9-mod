# -*- coding: utf-8 -*-
"""实时取景模式 · 模式声明与落地（lvmodes）

一个模式 = 一组跳板 + 若干要放进 scratch 的替换表 + 一堆门禁判据。
本模块只做「声明 → 计划」，不碰相机；真正下发由后续的现场工具负责。

当前只有一条参考模式 XPAN_24P（tier=探索），它的每个字段都能在
fixtures/xpan_forensics.json 里找到字节级出处。
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

from lvcore import (
    FW_HI, FW_LO, ArgRewrite, AsmError, CopyTable, EqImm, Hook, InstallPlan,
    ReturnValue, StorePair, build_install_plan, build_restore_plan, validate_hook,
)


# ---------------------------------------------------------------------------
# 模式声明
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ModeSpec:
    """一条实时取景模式的完整声明。"""
    mode_id: str
    #: "已验证" / "探索" / "证伪"
    tier: str
    title: str
    #: 输出几何 (w, h)
    geometry: Tuple[int, int]
    #: 目标宽高比枚举（0x900 = XPan）
    aspect_enum: int
    #: 机内菜单前置条件（照 XPan 的 UI 文案）
    menu_prereq: str
    hooks: Tuple[Hook, ...]
    #: 名字 -> (字节内容, 对齐要求)。落地时放进 scratch。
    tables: Dict[str, Tuple[bytes, int]] = field(default_factory=dict)
    #: Hook 名字 -> 替换表名；落地时把 CopyTable.src 改写成 scratch 里的实际地址
    table_bindings: Dict[str, str] = field(default_factory=dict)
    #: 动手前必须满足的门禁（描述用，真正校验在现场工具里）
    gates: Tuple[str, ...] = ()
    #: 证据等级 "A" / "B" / "C"
    evidence: str = "C"
    notes: str = ""


@dataclass
class ModePlan:
    """模式落地计划：先写表，再写跳板体，最后逐个打 B 钩子。"""
    install: InstallPlan
    #: (地址, 字节) —— 必须在打 B 钩子之前写进 scratch
    table_writes: List[Tuple[int, bytes]] = field(default_factory=list)
    #: 名字 -> 实际地址
    table_addrs: Dict[str, int] = field(default_factory=dict)
    total_scratch: int = 0

    def describe(self) -> str:
        lines = [self.install.describe()]
        for name, addr in sorted(self.table_addrs.items()):
            size = sum(len(b) for a, b in self.table_writes if a == addr)
            lines.append("  table %-18s @0x%x  %d B" % (name, addr, size))
        lines.append("  total scratch %d B" % self.total_scratch)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# 落地：把表放进 scratch 并回填 CopyTable.src
# ---------------------------------------------------------------------------

def _align(value: int, align: int) -> int:
    return (value + align - 1) & ~(align - 1)


def materialize(mode: ModeSpec, scratch_base: int) -> Tuple[Tuple[Hook, ...],
                                                        List[Tuple[int, bytes]],
                                                        Dict[str, int], int]:
    """把 mode.tables 排进 scratch，返回（改写后的 hooks, 表写入, 表地址, 占用字节）。"""
    cursor = scratch_base
    writes: List[Tuple[int, bytes]] = []
    addrs: Dict[str, int] = {}
    for name, (blob, align) in mode.tables.items():
        cursor = _align(cursor, max(align, 8))
        addrs[name] = cursor
        writes.append((cursor, blob))
        cursor += len(blob)
    used = cursor - scratch_base

    hooks: List[Hook] = []
    for hook in mode.hooks:
        bind = mode.table_bindings.get(hook.name)
        if bind is None:
            hooks.append(hook)
            continue
        if bind not in addrs:
            raise AsmError("hook %s 绑定了不存在的表 %s" % (hook.name, bind))
        if not isinstance(hook.action, CopyTable):
            raise AsmError("hook %s 绑定了表但动作不是 CopyTable" % hook.name)
        act = hook.action
        hooks.append(Hook(
            address=hook.address, expect=hook.expect, predicate=hook.predicate,
            action=CopyTable(src=addrs[bind], dst_reg=act.dst_reg, qwords=act.qwords,
                             ret_value=act.ret_value, ret_width=act.ret_width),
            name=hook.name, input_regs=hook.input_regs, clobbers=hook.clobbers,
            notes=hook.notes,
        ))
    return tuple(hooks), writes, addrs, used


def build_mode_plan(mode: ModeSpec, scratch_base: int) -> ModePlan:
    """纯函数：模式声明 + scratch 基址 → 完整落地计划。"""
    hooks, writes, addrs, used = materialize(mode, scratch_base)
    plan = build_install_plan(hooks, scratch_base + used)
    return ModePlan(install=plan, table_writes=writes, table_addrs=addrs,
                    total_scratch=used + plan.total_bytes())


# ---------------------------------------------------------------------------
# 参考模式：XPan 24p（照 S9MENU4.BIN 取证，tier=探索）
# ---------------------------------------------------------------------------

#: body 0x0670 的 memcpy 源，字节级取自 payload 0xa5d0（24 qword / 192 B）。
#: **字段语义未知**（无 FW 0210 镜像），只知道它是一张几何/画布描述符表。
XPAN_CROP_TABLE_24Q = b"".join(struct.pack("<Q", v) for v in (
    0x0000000000600002, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
    0x0000000000000000, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
    0x0013001200040000, 0x0000000000000012, 0x0000000000000000, 0x0000000000000000,
    0x0000000000000000, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
    0x0001000200000000, 0x0001000000000000, 0x0000000000000000, 0x0000000000010002,
    0x0000000000010000, 0x0000000100000000, 0x0001000000000000, 0x0000000000000000,
))

#: 12 条件 LV 门读的 6 个固件状态地址 + 期望值（payload 0xc88..0xcb8 字面量池）
XPAN_LV_GATE = (
    ("返回地址", 0x11E8ACCAC, "x30 必须等于它（只认唯一调用者）"),
    ("模式值", 0x116528928, "u16 == 314"),
    ("状态 A", 0x11644B870, "u32 == 1"),
    ("状态 B", 0x116527E42, "u8 == 6"),
    ("状态 C", 0x116524462, "u8 == 5"),
    ("状态 D", 0x116AECE39, "u8 == 5"),
    ("宽高比枚举", 0x116524466, "u16 == 0x900"),
)

#: 5 组「会话空闲」门，动手前必须全 0
IDLE_GATES = (
    0x115951D88, 0x115951D8C, 0x115952FF0, 0x115952FF4,
    0x115954258, 0x11595425C, 0x1159554C0, 0x1159554C4,
    0x115956728, 0x11595672C,
)

XPAN_24P = ModeSpec(
    mode_id="xpan_6k_24p",
    tier="探索",
    title="6K XPan 5952x2320 @24p（XPan 原生几何）",
    geometry=(5952, 2320),
    aspect_enum=0x900,
    menu_prereq="MOV 3:2 6K 24p（机内原生菜单，XPan 硬前置条件）",
    hooks=(
        Hook(address=0x11C99C890, expect=0xA9BE53F3,
             predicate=EqImm(reg=0, imm=314, width=32, uxth=True),
             action=ReturnValue(value=0x900, width=32),
             name="aspect-enum->0x900", input_regs=("x0",),
             notes="模式值 314 = 记录 +0x18 字段（24p 变体）"),
        Hook(address=0x11C784250, expect=0x71007C1F,
             predicate=EqImm(reg=0, imm=0x20, width=32),
             action=StorePair(dst_a="x1", val_a=5952, size_a=4,
                              dst_b="x2", val_b=2320, size_b=4,
                              ret_value=5952, ret_width=32),
             name="write-geometry-out-params", input_regs=("x0", "x1", "x2"),
             notes="原字 cmp w0,#31（32 路 switch）；劫持 index 0x20 写出 XPan 几何"),
        Hook(address=0x11CC86134, expect=0x52806540,
             predicate=EqImm(reg=0, imm=0x900, width=32),
             action=ArgRewrite(reg=0, value_true=2305, value_false=810, width=32),
             name="height-810->2305", input_regs=("x0",),
             notes="原字 mov w0,#810；与 aspect_enum_to_wh(0x11CC85D30) 同处 0x11CC85xxx"),
        Hook(address=0x11C784100, expect=0x71007C1F,
             predicate=EqImm(reg=0, imm=0x20, width=32),
             action=ReturnValue(value=4, width=32),
             name="switch-index->4", input_regs=("x0",),
             notes="0x11C784250 的孪生函数（同原字）"),
        Hook(address=0x11C7841A0, expect=0xF81E0FFE,
             predicate=EqImm(reg=0, imm=0x0000091000001740, width=64),
             action=ReturnValue(value=4, width=32),
             name="packed-geometry->index4", input_regs=("x0",),
             notes="判据是 (5952<<32)|2320 打包几何"),
        Hook(address=0x11C483CC0, expect=0xAA0103E2,
             predicate=EqImm(reg=0, imm=4179, width=32),
             action=CopyTable(src=0, dst_reg=1, qwords=24),
             name="crop-table-24q", input_regs=("x0", "x1"),
             clobbers=("x2",),
             notes="判据 4179 = 记录 +0x20/+0xD4 字段；src 由 table_bindings 回填"),
    ),
    tables={"xpan_crop_24q": (XPAN_CROP_TABLE_24Q, 16)},
    table_bindings={"crop-table-24q": "xpan_crop_24q"},
    gates=(
        "5 组会话空闲字全 0",
        "返回地址 == 0x11E8ACCAC",
        "0x11644B870 == 1 / 0x116528928 == 314 / 0x116527E42 == 6",
        "0x116524462 == 5 / 0x116AECE39 == 5",
        "两处固件 u16 宽高比枚举已 == 0x900",
        "机内菜单已选 MOV 3:2 6K 24p",
    ),
    evidence="A",
    notes="6 个钩子全部由字面量池恢复指针反证（resume == hook+4）。表字段语义未知（B 级）。",
)


MODES: Dict[str, ModeSpec] = {XPAN_24P.mode_id: XPAN_24P}


def get(mode_id: str) -> ModeSpec:
    if mode_id not in MODES:
        raise KeyError("unknown mode %r; have %s" % (mode_id, sorted(MODES)))
    return MODES[mode_id]


def validate_all() -> Dict[str, List[str]]:
    """对所有模式跑 lvcore.validate_hook + 落地自检，返回 {mode_id: [问题]}。"""
    out: Dict[str, List[str]] = {}
    for mid, mode in MODES.items():
        problems: List[str] = []
        for hook in mode.hooks:
            problems += ["%s: %s" % (hook.name, p) for p in validate_hook(hook)]
        if not (FW_LO <= mode.aspect_enum <= FW_HI or 0 < mode.aspect_enum < 0x10000):
            problems.append("aspect_enum 0x%x 看起来不像枚举值" % mode.aspect_enum)
        try:
            plan = build_mode_plan(mode, 0x11E5B7000)
        except AsmError as exc:
            problems.append("plan: %s" % exc)
        else:
            if plan.total_scratch > 0x1000:
                problems.append("scratch 占用 %d B 超过 4 KiB 预算" % plan.total_scratch)
        out[mid] = problems
    return out
