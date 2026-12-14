#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bt_flash_ram.py —— 「已过实拍/bt_flash」蓝牙闪光灯模块统一入口。

本目录自包含：JSON 规格 + 原始 .bin 载荷 + 三个能力脚本 + 本统一工具。
依赖只有主仓 tools/mlconsole.py 与 pip 包 keystone-engine / capstone / unicorn（仅离线自检用）。

子命令：
  selftest                       离线全量自检（规格/哈希/重组装/Unicorn 7 例/MAC 注入）
  status    --mode adi|ble       读回当前状态（adi：遥测；ble：入口字 + 邮箱）
  apply     --mode adi|ble --port COM4
  restore   --mode adi|ble --port COM4
  gatt      --port COM4 --mac AA:BB:CC:DD:EE:FF [--dry-run]
  fec/cal   --port COM4 ...     仅 adi 模式：在线调曝光补偿 / 校准系数
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = {
    "adi": "hook_shutter_adi_ttl.py",
    "ble": "hook_shutter_ble_flash.py",
    "gatt": "hotpatch_live_bt.py",
}


def _load(name: str, fn: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _relay(mode: str, argv: list[str]) -> int:
    """把参数原样转交给归档内的能力脚本（同进程 runpy）。"""
    path = os.path.join(HERE, SCRIPTS[mode])
    old = sys.argv
    sys.argv = [path] + argv
    try:
        runpy.run_path(path, run_name="__main__")
        return 0
    except SystemExit as e:
        if e.code is None:
            return 0
        if isinstance(e.code, int):
            return e.code
        print(e.code, file=sys.stderr)
        return 1
    finally:
        sys.argv = old


def cmd_selftest(_a) -> int:
    adi = _load("bt_adi", SCRIPTS["adi"])
    ble = _load("bt_ble", SCRIPTS["ble"])
    hot = _load("bt_hot", SCRIPTS["gatt"])
    fails: list[str] = []

    def chk(cond: bool, label: str) -> None:
        print(("  [ok]   " if cond else "  [FAIL] ") + label)
        if not cond:
            fails.append(label)

    ok_all = True
    for fn in ("adi_ttl.json", "ble_flash.json", "bt_gatt.json"):
        print("== " + fn)
        spec = json.load(open(os.path.join(HERE, fn), encoding="utf-8"))
        prov = spec["provenance"]
        chk("id" in spec and "semantics" in spec and "provenance" in spec, "规格基本字段齐全")
        chk(prov["author"] == "@blink1xxxx1", "标注作者 @blink1xxxx1")
        chk(all("效果自观" in s for s in (spec["summary"], spec["note"],
                                          prov.get("on_camera", ""), spec["semantics"].get("effect_note", ""))),
            "summary/note/on_camera/effect_note 均已注明「效果自观」")
        for b in spec.get("blobs", []):
            data = open(os.path.join(HERE, b["file"]), "rb").read()
            chk(len(data) == b["size"] and _sha(data) == b["sha256"], "blob %s %d B sha256 对账" % (b["file"], b["size"]))
        if spec.get("payload"):
            p = spec["payload"]
            data = open(os.path.join(HERE, p["file"]), "rb").read()
            chk(len(data) == p["size"] and _sha(data) == p["sha256"], "payload %s %d B sha256 对账" % (p["file"], p["size"]))
        ok_all &= not any(fails)

    print("== 重组装对账（keystone 现场编，与归档 bin 逐字节比）")
    adi_code = adi.build_trampoline()
    chk(adi_code == open(os.path.join(HERE, "adi_ttl_tramp.bin"), "rb").read(), "ADI trampoline %d B" % len(adi_code))
    chk(adi.build_telem_init() == open(os.path.join(HERE, "adi_ttl_telem.bin"), "rb").read(), "ADI telemetry init 64 B")
    chk(adi.build_lut_bytes() == open(os.path.join(HERE, "adi_ttl_lut.bin"), "rb").read(), "ADI EXP2 LUT 32 B")
    ble_code = ble.build_trampoline()
    chk(ble_code == open(os.path.join(HERE, "ble_flash_tramp.bin"), "rb").read(), "BLE 固定功率 trampoline %d B" % len(ble_code))

    print("== 入口 BL 编码对账")
    adi_spec = json.load(open(os.path.join(HERE, "adi_ttl.json"), encoding="utf-8"))
    ble_spec = json.load(open(os.path.join(HERE, "ble_flash.json"), encoding="utf-8"))
    stock = adi.enc_bl(adi.HOOK_VA, adi.ORIG_VA)
    chk("0x%08X" % stock == adi_spec["qwords"][0]["stock_word"] == ble_spec["qwords"][0]["stock_word"], "原厂 BL = 0x%08X" % stock)
    chk("0x%08X" % adi.enc_bl(adi.HOOK_VA, adi.TRAMP_VA) == adi_spec["qwords"][0]["patch_word"], "ADI 新 BL = %s" % adi_spec["qwords"][0]["patch_word"])
    chk("0x%08X" % ble.enc_bl(ble.HOOK_VA, ble.TRAMP_VA) == ble_spec["qwords"][0]["patch_word"], "BLE 新 BL = %s" % ble_spec["qwords"][0]["patch_word"])

    print("== GATT payload MAC 注入对账")
    raw = open(os.path.join(HERE, "s9_bt_flash.bin"), "rb").read()
    mac = hot.parse_mac("02:BA:66:11:22:33")
    patched = hot.patch_payload_mac(raw, mac)
    import struct
    chk(len(patched) == len(raw) == 968, "payload 968 B 不变长")
    chk(patched[hot.OFF_MAC_DATA:hot.OFF_MAC_DATA + 6] == mac, "0x3B8 处 6 B MAC = 02:BA:66:11:22:33")
    chk(struct.unpack_from("<I", patched, hot.OFF_CMP_LO16)[0] == 0x52800005 | ((mac[0] | mac[1] << 8) << 5), "0x30C movz lo16")
    chk(struct.unpack_from("<I", patched, hot.OFF_CMP_HI16)[0] == 0x72A00005 | ((mac[2] | mac[3] << 8) << 5), "0x310 movk hi16")
    chk(struct.unpack_from("<I", patched, hot.OFF_CMP_B45)[0] == 0x52800005 | ((mac[4] | mac[5] << 8) << 5), "0x320 movz b45")

    print("== ADI Unicorn 单元测试（7 组）")
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            adi.run_unicorn_tests(adi_code)
        chk(True, "run_unicorn_tests 无断言失败")
    except Exception as e:  # noqa: BLE001
        chk(False, "run_unicorn_tests: %r" % (e,))
    for line in buf.getvalue().splitlines():
        print("    " + line)

    print("== 结果:", "PASS" if ok_all else "FAIL")
    return 0 if ok_all else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="S9 蓝牙闪光灯模块（已过实拍/bt_flash）统一入口")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("selftest", help="离线全量自检")
    p.set_defaults(fn=cmd_selftest)

    for name, help_ in (("apply", "安装 / 挂钩"), ("restore", "写回原厂 BL")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--mode", choices=["adi", "ble"], default="adi")
        p.add_argument("--port", default="COM4")
        p.set_defaults(fn=lambda a, n=name: _relay(a.mode, ["--port", a.port] + (["--restore"] if n == "restore" else [])))

    p = sub.add_parser("status", help="读回状态（adi：遥测；ble：入口字）")
    p.add_argument("--mode", choices=["adi", "ble"], default="adi")
    p.add_argument("--port", default="COM4")
    p.set_defaults(fn=lambda a: _relay("adi", ["--port", a.port, "--status"]) if a.mode == "adi" else _relay("ble", ["--dry-run"]))

    p = sub.add_parser("fec", help="ADI 在线曝光补偿（EV）")
    p.add_argument("ev", type=float)
    p.add_argument("--port", default="COM4")
    p.set_defaults(fn=lambda a: _relay("adi", ["--port", a.port, "--fec", str(a.ev)]))

    p = sub.add_parser("cal", help="ADI 在线校准系数 cal_k")
    p.add_argument("k", type=int)
    p.add_argument("--port", default="COM4")
    p.set_defaults(fn=lambda a: _relay("adi", ["--port", a.port, "--cal", str(a.k)]))

    p = sub.add_parser("gatt", help="机身 /usr/pvc/bin/bt 热补丁（BLE GATT 客户端）")
    p.add_argument("--port", default="COM4")
    p.add_argument("--mac", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=lambda a: _relay("gatt", ["--port", a.port, "--mac", a.mac] + (["--dry-run"] if a.dry_run else [])))

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
