# -*- coding: utf-8 -*-
"""实时取景模式 · 档位归属与地址台账（lvregistry）

回答三个问题：
  1. 一个档位属于哪一档：**已验证 / 探索 / 证伪**
  2. 一个地址被谁占用（跨档位冲突检查）
  3. 探索档位有没有违反硬约束（不碰 LV 绘制链、不碰证伪地址、scratch 不重叠）

已验证档位的数据源是 `data/verified_modes_manifest.json`（**只读**，本模块不改它）。
"""
from __future__ import annotations

import io
import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

import lvcore
from lvmodes import MODES, IDLE_GATES

TIERS = ("已验证", "探索", "证伪")

#: lumix-s9-mod 主仓（只读）
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(PROJECT_ROOT, "data", "verified_modes_manifest.json")


@dataclass(frozen=True)
class TierEntry:
    tier: str
    owner: str
    summary: str
    addresses: Tuple[int, ...] = ()
    evidence: str = "C"
    notes: str = ""


# ---------------------------------------------------------------------------
# 已验证（只读引用 lumix-s9-mod manifest）
# ---------------------------------------------------------------------------

def load_verified(path: str = MANIFEST) -> List[TierEntry]:
    """只读读取 manifest，把 14 条 verified + 1 条 pending 转成 TierEntry。"""
    if not os.path.exists(path):
        return []
    with io.open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    out: List[TierEntry] = []
    for stage in data.get("verified_pass_stages", []):
        flags = stage.get("flags", [])
        out.append(TierEntry(
            tier="已验证",
            owner=stage.get("stage_id", "?"),
            summary=stage.get("summary") or stage.get("track", ""),
            evidence="A",
            notes="tool=%s mode=%s flags=%s" % (
                stage.get("tool", "-"), stage.get("mode_arg", "-"), ",".join(flags) or "-"),
        ))
    for stage in data.get("pending_verification_stages", []):
        out.append(TierEntry(
            tier="探索",
            owner=stage.get("stage_id", "?"),
            summary=stage.get("track", ""),
            evidence="C",
            notes="pending；tool=%s flags=%s" % (
                stage.get("tool", "-"), ",".join(stage.get("flags", [])) or "-"),
        ))
    return out


def all_verified_are_no_lv(path: str = MANIFEST) -> Tuple[bool, List[str]]:
    """核对「15 档没有一档验证过实时取景」这个断言。"""
    if not os.path.exists(path):
        return False, ["manifest 不存在: %s" % path]
    with io.open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    offenders: List[str] = []
    checked = 0
    for stage in list(data.get("verified_pass_stages", [])) + \
            list(data.get("pending_verification_stages", [])):
        flags = stage.get("flags", [])
        if not flags:
            continue          # 非 mlmode 档（S0b / S1 / X422）本来就不带 LV 标志
        checked += 1
        if "--no-lv" not in flags:
            offenders.append("%s flags=%s" % (stage.get("stage_id"), flags))
    return (not offenders), ["检查了 %d 条带 flags 的档位" % checked] + offenders


# ---------------------------------------------------------------------------
# 证伪 / 禁区
# ---------------------------------------------------------------------------

#: lumix-s9-mod 把这些地址归入「archive/error_attempts/02_证伪档案_勿装机」，LV 档位不得使用。
FALSIFIED_ADDRESSES: Dict[int, str] = {
    0x11D568F00: "证伪档案：25.00p fps 槽位（mlmode_a123e3e_git版.py:134）",
    0x11D568F60: "证伪档案：24.00p fps 槽位（mlmode_a123e3e_git版.py:135）",
    0x11D568FC0: "证伪档案：23.98p fps 槽位（mlmode_a123e3e_git版.py:136）",
}

#: XPan 已证明「完全不碰」的 LV 绘制链。LV 档位同样不得碰（这是本范式的核心约束）。
FORBIDDEN_LV_CHAIN: Tuple[int, ...] = (
    0x11CC85D6C, 0x11CC85D74, 0x11CC85DC4, 0x11CC85DCC,   # aspect_enum_to_wh 4 个 movz
    0x11CB97AE0, 0x11CB963C0, 0x11CC993DC,               # LV 消费 / 队列 / 分发
    0x11E3E1798, 0x11E3D7814, 0x11E3D7820,               # LV_ASPECT / LV_MATCH
    0x11CA86E88, 0x11CA88A50, 0x11CA92E00, 0x11CA968E0,   # LV_POOL
    0x11CB953E0, 0x11CBA9708, 0x11CC62DC0,
    0x11CA8E134, 0x11CA8E13C, 0x11CA8E0E4,               # UHD/C4K lv_w / lv_h
    0x11E3CD960,                                          # 传感器模式 LUT
    0x11E3F58C0,                                          # 传感器时序表
    0x11E5B6000,                                          # mlmode CTU scratch
    0x11CBE9EFC,                                          # APS-C C4K 硬编码
)

#: `disp_letterbox_wrapper` 13 条指令的区间 —— 就地改写会掉线，跳板法也不许碰。
FORBIDDEN_SPAN = (0x11CC5FA74, 0x11CC5FAA4)


# ---------------------------------------------------------------------------
# 探索档位（来自 lvmodes）
# ---------------------------------------------------------------------------

def exploring() -> List[TierEntry]:
    out: List[TierEntry] = []
    for mid, mode in MODES.items():
        out.append(TierEntry(
            tier=mode.tier,
            owner=mid,
            summary=mode.title,
            addresses=tuple(h.address for h in mode.hooks),
            evidence=mode.evidence,
            notes=mode.notes,
        ))
    return out


# ---------------------------------------------------------------------------
# 台账与冲突
# ---------------------------------------------------------------------------

def address_ledger() -> Dict[int, List[Tuple[str, str]]]:
    """地址 -> [(tier, owner)]，跨档位共用地址一眼可见。"""
    ledger: Dict[int, List[Tuple[str, str]]] = {}
    for entry in exploring():
        for addr in entry.addresses:
            ledger.setdefault(addr, []).append((entry.tier, entry.owner))
    for addr, why in FALSIFIED_ADDRESSES.items():
        ledger.setdefault(addr, []).append(("证伪", why))
    return ledger


def conflicts() -> List[str]:
    """探索档位的硬约束自检。空列表 = 全部通过。"""
    problems: List[str] = []
    forbidden = set(FORBIDDEN_LV_CHAIN)
    lo, hi = FORBIDDEN_SPAN

    for mid, mode in MODES.items():
        for hook in mode.hooks:
            if hook.address in forbidden:
                problems.append("%s/%s 钩在禁区地址 0x%08X（LV 绘制链）"
                                % (mid, hook.name, hook.address))
            if lo <= hook.address <= hi:
                problems.append("%s/%s 钩在 disp_letterbox_wrapper 区间 0x%08X"
                                % (mid, hook.name, hook.address))
            if hook.address in FALSIFIED_ADDRESSES:
                problems.append("%s/%s 用了证伪地址 0x%08X：%s"
                                % (mid, hook.name, hook.address,
                                   FALSIFIED_ADDRESSES[hook.address]))

        # 模式必须能落地，且 scratch 不与已占用区间重叠
        from lvmodes import build_mode_plan
        try:
            plan = build_mode_plan(mode, lvcore.DEFAULT_POOL[0])
        except Exception as exc:
            problems.append("%s 落地失败：%s" % (mid, exc))
            continue
        base = lvcore.DEFAULT_POOL[0]
        end = base + plan.total_scratch
        for name, o0, o1 in lvcore.OCCUPIED:
            if lvcore.overlaps(base, end, o0, o1):
                problems.append("%s scratch 0x%x..0x%x 与 %s (0x%x..0x%x) 重叠"
                                % (mid, base, end, name, o0, o1))
        if end > lvcore.DEFAULT_POOL[1]:
            problems.append("%s scratch 0x%x 超出候选池上界 0x%x"
                            % (mid, end, lvcore.DEFAULT_POOL[1]))

        # 表地址必须落在固件窗口内
        for tname, taddr in plan.table_addrs.items():
            if not (lvcore.FW_LO <= taddr < lvcore.FW_HI):
                problems.append("%s 表 %s 地址 0x%x 不在固件窗口" % (mid, tname, taddr))

    # 钩子地址互相重复
    seen: Dict[int, str] = {}
    for mid, mode in MODES.items():
        for hook in mode.hooks:
            if hook.address in seen:
                problems.append("钩子地址 0x%08X 被 %s 和 %s 同时使用"
                                % (hook.address, seen[hook.address], mid))
            seen[hook.address] = mid

    return problems


def report() -> str:
    lines: List[str] = []
    lines.append("=== 档位归属 ===")
    verified = load_verified()
    for tier in TIERS:
        if tier == "已验证":
            items = [e for e in verified if e.tier == "已验证"]
        elif tier == "探索":
            items = exploring() + [e for e in verified if e.tier == "探索"]
        else:
            items = [TierEntry("证伪", hex(a), why) for a, why in FALSIFIED_ADDRESSES.items()]
        lines.append("  [%s] %d 条" % (tier, len(items)))
        for e in items:
            lines.append("      %-22s %s" % (e.owner, (e.summary or "")[:60]))
    ok, detail = all_verified_are_no_lv()
    lines.append("")
    lines.append("=== 15 档是否全部 --no-lv ===")
    lines.append("  %s  %s" % ("是" if ok else "否", "；".join(detail)))
    lines.append("")
    lines.append("=== 探索档位硬约束自检 ===")
    probs = conflicts()
    if not probs:
        lines.append("  全部通过（不碰 LV 绘制链 / 不碰证伪地址 / scratch 不重叠 / 钩子不重复）")
    else:
        for p in probs:
            lines.append("  !! " + p)
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())