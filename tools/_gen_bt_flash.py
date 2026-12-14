#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_gen_bt_flash.py —— 生成「已过实拍/bt_flash」的规格 JSON 与原始载荷 bin。
参照已过实拍/prores_menu_ram/ 的归档格式（JSON 规格 + .bin 原始载荷 + 独立 .py 工具 + README）。
用法：python -X utf8 tools/_gen_bt_flash.py [--check]
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "已过实拍", "bt_flash")
SRC = os.path.join(ROOT, "开发者提交", "蓝牙闪光灯", "bt_flash")

AUTHOR = "@blink1xxxx1"
PR = "wlxz-v/lumix-s9-mod#4 (tools/bt_flash)"
PR_URL = "https://github.com/wlxz-v/lumix-s9-mod/pull/4"
COMMIT = "eed6470bb2e9d53f521ecbc471a5e8187e7d0012"
FW = "DC-S9 MC8259 FW 0210"
EFFECT = "效果自观"


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _q(u: int) -> str:
    return "0x%016X" % u


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    adi = _load("bt_adi", os.path.join(OUT, "hook_shutter_adi_ttl.py"))
    with contextlib.redirect_stdout(io.StringIO()):
        ble = _load("bt_ble", os.path.join(OUT, "hook_shutter_ble_flash.py"))
        adi_code = adi.build_trampoline()
        adi_telem = adi.build_telem_init()
        adi_lut = adi.build_lut_bytes()
        ble_code = ble.build_trampoline()
    hot = _load("bt_hot", os.path.join(OUT, "hotpatch_live_bt.py"))

    payload = open(os.path.join(OUT, "s9_bt_flash.bin"), "rb").read()
    stock_bl = adi.enc_bl(adi.HOOK_VA, adi.ORIG_VA)
    adi_new_bl = adi.enc_bl(adi.HOOK_VA, adi.TRAMP_VA)
    ble_new_bl = adi.enc_bl(adi.HOOK_VA, ble.TRAMP_VA)
    rest65a0 = hot.enc_bl(0x4065A0, 0x401880)

    bins = {
        "adi_ttl_tramp.bin": adi_code,
        "adi_ttl_telem.bin": adi_telem,
        "adi_ttl_lut.bin": adi_lut,
        "ble_flash_tramp.bin": ble_code,
    }

    adi_spec = {
        "id": "bt_flash_adi_ttl",
        "name": "蓝牙闪光灯 · 0ms 零延迟 ADI 自动 TTL 快门钩子（距离 + 曝光）",
        "note": "%d B ARM64 trampoline @ 0x11E5B4C00 + 64 B telemetry @ 0x11E5B4F00 + 32 B EXP2 LUT @ 0x11E5B4F40；"
                "挂钩 P06 0x11CBFF970（原 b 0x11CC29700）；读 p_cur / Tv / Av / Sv / Bv 实时算 bright_pct，"
                "经共享 BLE 邮箱 0x10169F100 触发单次闪光；%s"
                % (len(adi_code), EFFECT),
        "summary": "0ms 零延迟 ADI（距离 + 曝光）自动 TTL 闪光快门钩子；" + EFFECT,
        "firmware": FW,
        "track": "Track BT-Flash / 蓝牙闪光灯",
        "risk": 3,
        "flags": ["bluetooth", "needs_ble_lamp", "effect_self_observe"],
        "order": ["fw"],
        "provenance": {
            "author": AUTHOR,
            "author_url": "https://github.com/blink1xxxx1",
            "source_pr": PR,
            "source_pr_url": PR_URL,
            "source_commit": COMMIT,
            "source": "开发者提交/蓝牙闪光灯/bt_flash/hook_shutter_adi_ttl.py",
            "extracted_by": "tools/_gen_bt_flash.py（2026-12-15 归档）",
            "verified_offline": "钩子 trampoline/telemetry/LUT 由 keystone/struct 现场重组装，与归档 bin 的 sha256 逐一相符；"
                               "7 组 Unicorn ARM64 单元测试全过（docs_31_原始PR说明.md §3.3/§4）",
            "on_camera": "提交作者 " + AUTHOR + " 称已完成实拍（本仓未见独立实拍证据文件，归档依据为作者声明）；" + EFFECT,
            "effect_note": EFFECT,
        },
        "semantics": {
            "purpose": "机身内置蓝牙直连外置 BLE LED 闪光灯：原生实体快门在 0x11CBFF970 被劫持到 RAM 跳板，<2 µs 算光并写共享邮箱；"
                       "无手机、无遥控器、无热靴引闪器；零 RTOS 休眠、零预闪、单次 BLE 指令",
            "formula": "exp_ev = clamp((Tv_still - 1451) + Av_still - Sv_still + fec_bias, 0, 2560); "
                       "bright_pct = clamp(cal_k * 2^(exp_ev/256) / clamp(p_cur, 100, 8000)^2, 15, 100)",
            "ambient_fill": "Ev_still = Tv + Av - Sv；Bv >= Ev_still 时 bright_pct >>= 2；Bv >= Ev_still - 256 时 >>= 1",
            "defaults": {"cal_k": adi.DEFAULT_CAL_K, "fec_q8": adi.DEFAULT_FEC_Q8, "main_ms": 200,
                         "exp2_lut": adi.EXP2_LUT},
            "registers": {
                "HOOK_VA": hex(adi.HOOK_VA), "ORIG_VA": hex(adi.ORIG_VA),
                "TRAMP_VA": hex(adi.TRAMP_VA), "TELEM_VA": hex(adi.TELEM_VA), "LUT_VA": hex(adi.LUT_VA),
                "MAILBOX_VA": hex(adi.MAILBOX_VA), "PCUR_VA": hex(adi.PCUR_VA), "PINF_VA": hex(adi.PINF_VA),
                "BV_VA": hex(adi.BV_VA), "TV_VA": hex(adi.TV_VA), "AV_VA": hex(adi.AV_VA), "SV_VA": hex(adi.SV_VA),
            },
            "mailbox": {"magic": "0x5339464C ('S9FL')", "state_ready_armed": 4, "trigger_seq_off": "0x0C",
                        "bright_pct_off": "0x14", "pulse_ms_off": "0x18"},
            "cli": {"--test": "Capstone 反汇编 + 7 组 Unicorn 单元测试", "--fec EV": "在线改 fec_bias",
                    "--cal N": "在线改 cal_k", "--status": "读 0x11E5B4F00 遥测", "--restore": "写回原厂 BL"},
            "effect_note": EFFECT,
            "known_notes": [
                "DEFAULT_CAL_K=140000（代码实际值）；--cal 的 argparse help 仍写 default 10000，以代码常量为准",
                "DEFAULT_FEC_Q8=0（0.00 EV）；7 组单测都显式传 fec=-179（-0.70 EV），默认路径未单独入测",
                "文件头注释里的 0x11E5B4800 / 0x11E5B4B00 是旧地址；实际常量 TRAMP_VA=0x11E5B4C00 / TELEM_VA=0x11E5B4F00",
                "三套 hook 的写路径未见 ic iallu/ic ivau 清 I-cache（历史复核意见，见 开发者提交/PR4_复核结论.md）",
            ],
            "restore": "eq 写 0x11CBFF970 低 32 位回原厂 BL 0x%08X；RAM-only，断电即复原" % stock_bl,
        },
        "qwords": [{
            "va": hex(adi.HOOK_VA), "part": "P06", "name": "adi_ttl_shutter_hook_bl",
            "width": 32, "stock_word": "0x%08X" % stock_bl, "patch_word": "0x%08X" % adi_new_bl,
            "desc": "0x11CBFF970 低 32 位：bl 0x11CC29700 → bl 0x11E5B4C00（高 32 位原样保留，只写低字）",
        }],
        "blobs": [
            {"name": "adi_tramp", "va": hex(adi.TRAMP_VA), "size": len(adi_code),
             "file": "adi_ttl_tramp.bin", "sha256": sha256(adi_code)},
            {"name": "adi_telem_init", "va": hex(adi.TELEM_VA), "size": len(adi_telem),
             "file": "adi_ttl_telem.bin", "sha256": sha256(adi_telem)},
            {"name": "adi_exp2_lut", "va": hex(adi.LUT_VA), "size": len(adi_lut),
             "file": "adi_ttl_lut.bin", "sha256": sha256(adi_lut)},
        ],
    }

    ble_spec = {
        "id": "bt_flash_ble_fixed",
        "name": "蓝牙闪光灯 · 固定功率快门同步钩（56 B 最小版）",
        "note": "56 B 最小快门→BLE 触发 trampoline @ 0x11E5B7000（固定功率版）：挂钩 P06 0x11CBFF970，"
                "每次快门把共享邮箱 0x10169F100 +0x0C 的 trigger_seq 加 1 后跳回原厂；%s" % EFFECT,
        "summary": "固定功率快门→BLE 触发同步钩（56 B 最小版）；" + EFFECT,
        "firmware": FW,
        "track": "Track BT-Flash / 蓝牙闪光灯",
        "risk": 3,
        "flags": ["bluetooth", "needs_ble_lamp", "effect_self_observe"],
        "order": ["fw"],
        "provenance": {
            "author": AUTHOR,
            "author_url": "https://github.com/blink1xxxx1",
            "source_pr": PR,
            "source_pr_url": PR_URL,
            "source_commit": COMMIT,
            "source": "开发者提交/蓝牙闪光灯/bt_flash/hook_shutter_ble_flash.py",
            "extracted_by": "tools/_gen_bt_flash.py（2026-12-15 归档）",
            "verified_offline": "56 B trampoline 由原脚本 build_trampoline() 重新生成，与归档 bin 的 sha256 相符；"
                               "14 条指令逐字核对（stp/…/dc civac/dsb sy/bl/ldp/ret）",
            "on_camera": "提交作者 " + AUTHOR + " 称已完成实拍（本仓未见独立实拍证据文件，归档依据为作者声明）；" + EFFECT,
            "effect_note": EFFECT,
        },
        "semantics": {
            "purpose": "最小化快门→BLE 同步：每次快门让 trigger_seq++；亮度/脉宽取邮箱当前值（由 hotpatch 侧默认 100% / 200 ms）",
            "mailbox": {"MAILBOX_VA": hex(ble.MAILBOX_VA), "trigger_seq_off": "0x0C", "op": "ldr w10,[x9,#0xc]; add w10,w10,#1; str w10,[x9,#0xc]; dc civac x9; dsb sy"},
            "cli": {"--dry-run": "只打印反汇编", "--restore": "写回原厂 BL"},
            "effect_note": EFFECT,
            "known_notes": [
                "本最小版不检查邮箱 magic / state==4：灯未就绪时按快门也会让 trigger_seq 递增（历史复核意见）",
                "与 ADI 版二选一（同一入口 0x11CBFF970）；ADI 版安装时会把已装的 BLE hook 静默接管",
            ],
            "restore": "eq 写 0x11CBFF970 低 32 位回原厂 BL 0x%08X；RAM-only，断电即复原" % stock_bl,
        },
        "qwords": [{
            "va": hex(ble.HOOK_VA), "part": "P06", "name": "ble_fixed_shutter_hook_bl",
            "width": 32, "stock_word": "0x%08X" % stock_bl, "patch_word": "0x%08X" % ble_new_bl,
            "desc": "0x11CBFF970 低 32 位：bl 0x11CC29700 → bl 0x11E5B7000（高 32 位原样保留，只写低字）",
        }],
        "blobs": [
            {"name": "ble_fixed_tramp", "va": hex(ble.TRAMP_VA), "size": len(ble_code),
             "file": "ble_flash_tramp.bin", "sha256": sha256(ble_code)},
        ],
    }

    gatt_spec = {
        "id": "bt_flash_gatt",
        "name": "蓝牙闪光灯 · 机身 /usr/pvc/bin/bt 活体热补丁（BLE GATT 客户端 968 B payload）",
        "note": "RAM 热补丁机身 Linux 蓝牙进程 /usr/pvc/bin/bt（Android 7 Fluoride，非 PIE 基址 0x400000）："
                "把 968 B BLE GATT 客户端 payload 写进未使用工厂射频测试洞 0x4027E0..0x402BA8，"
                "改入口 BL / 回调表 / 1-shot printf@got.plt 拉起 s9_flash_thread，运行时按 --mac 注入目标灯 MAC；%s" % EFFECT,
        "summary": "机身蓝牙 /usr/pvc/bin/bt 活体热补丁：968 B GATT 客户端 payload + 回调表 + 1-shot GOT 钩子；" + EFFECT,
        "firmware": FW,
        "track": "Track BT-Flash / 蓝牙闪光灯",
        "risk": 3,
        "flags": ["bluetooth", "needs_ble_lamp", "effect_self_observe"],
        "order": ["fw"],
        "provenance": {
            "author": AUTHOR,
            "author_url": "https://github.com/blink1xxxx1",
            "source_pr": PR,
            "source_pr_url": PR_URL,
            "source_commit": COMMIT,
            "source": "开发者提交/蓝牙闪光灯/bt_flash/hotpatch_live_bt.py + s9_bt_flash.c/.ld/.bin",
            "extracted_by": "tools/_gen_bt_flash.py（2026-12-15 归档）",
            "verified_offline": "payload 968 B sha256 e38024c4902d357ca817603d3c93ebfac7e87c2b24f2fed1ae3b4d827768c457；"
                               "hotpatch_live_bt.py --dry-run --mac 正常输出 Patched 968 B payload；MAC 注入偏移 0x3B8/0x30C/0x310/0x320 自洽",
            "on_camera": "提交作者 " + AUTHOR + " 称已完成实拍（本仓未见独立实拍证据文件，归档依据为作者声明）；" + EFFECT,
            "effect_note": EFFECT,
        },
        "semantics": {
            "target": "/usr/pvc/bin/bt（非 PIE ARM64 ELF，加载基址 0x400000；Android 7 Fluoride；开机由 nwa 预拉起常驻）",
            "runtime_discovery": "hotpatch 不假设固定基址：用 RAM stub（STUB_VA/OUT_VA）扫描 0x103700000..0x10D700000 找 bt text base、COW .got.plt、.bss",
            "payload": {"rel_va": "0x27E0", "sym_spawn": hex(hot.SYM_SPAWN), "size": len(payload),
                        "file": "s9_bt_flash.bin", "sha256": sha256(payload)},
            "cave": "bt_base + 0x27E0（BtRadioLaw_* 未使用工厂射频测试函数洞，968 B）",
            "callbacks": {
                "open_cb": {"rel_va": "0x17B90", "value": hex(hot.SYM_OPEN_CB)},
                "close_cb": {"rel_va": "0x17B98", "value": hex(hot.SYM_CLOSE_CB)},
                "get_gatt_db_cb": {"rel_va": "0x17C68", "value": hex(hot.SYM_DB_CB)},
            },
            "entry_restore": {"rel_va": "0x65A0", "low_word": "0x%08X" % rest65a0, "desc": "低 32 位写回 bl 0x401880"},
            "got_hook": "bt_data + 0x1F8（printf@got.plt）← SYM_SPAWN 0x4027E0（1-shot，触发后回调里恢复原厂 libc printf）；"
                        "bt_bss + 0xF00/F08 清零，+0xF10 存 libc_printf",
            "mailbox": {"VA": hex(hot.MAILBOX_VA), "layout": "magic/state/conn_id/trigger_seq/done_seq/bright_pct/pulse_ms/heartbeat（32 B）"},
            "mac_patch_offsets": {"data": hex(hot.OFF_MAC_DATA), "cmp_lo16": hex(hot.OFF_CMP_LO16),
                                  "cmp_hi16": hex(hot.OFF_CMP_HI16), "cmp_b45": hex(hot.OFF_CMP_B45)},
            "scanner": {"STUB_VA": hex(hot.STUB_VA), "OUT_VA": hex(hot.OUT_VA),
                        "WAIT_FNPTR": hex(hot.WAIT_FNPTR), "WAIT_STOCK": hex(hot.WAIT_STOCK)},
            "usage": "hotpatch_live_bt.py --port COM4 --mac AA:BB:CC:DD:EE:FF → 相机菜单点一次「蓝牙→配对」或开关蓝牙，3~5 秒自动连灯",
            "effect_note": EFFECT,
            "known_notes": [
                "历史复核意见（开发者提交/PR4_复核结论.md）：s9_bt_flash.bin 与同 PR 的 s9_bt_flash.c 不是同版（0x402ae0 多写 st[3]；0xCE81 vs 0x81CE；msleep 2000/1500、600/1000 不等）；bin sha256 与 PR 一致，源码重建不出它",
                "hotpatch_live_bt.py 无 --restore/undo 子命令，只回读 GOT 一处（历史复核意见）",
                "bt 进程被重启（Wi-Fi 重启 / 断电 / 拨电源 OFF）后热补丁失效，需重新执行",
            ],
        },
        "payload": {"file": "s9_bt_flash.bin", "size": len(payload), "sha256": sha256(payload)},
        "qwords": [],
        "blobs": [],
    }

    if a.check:
        ok = True
        for fn, data in bins.items():
            p = os.path.join(OUT, fn)
            same = os.path.isfile(p) and open(p, "rb").read() == data
            print(("[OK] " if same else "[DIFF] ") + fn)
            ok &= same
        print("check", "PASS" if ok else "FAIL")
        return 0 if ok else 1

    for fn, data in bins.items():
        with open(os.path.join(OUT, fn), "wb") as f:
            f.write(data)
        print("bin", fn, len(data), sha256(data))
    for fn, obj in (("adi_ttl.json", adi_spec), ("ble_flash.json", ble_spec), ("bt_gatt.json", gatt_spec)):
        with open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="\n") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("json", fn)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
