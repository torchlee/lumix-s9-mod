#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""" 已过实拍模块 · 统一离线/串口激活 CLI（网页、S9_INJECT.bat 与手工命令共用同一份 schema 11 载荷）。

    python -X utf8 tools/archive_cli.py list
    python -X utf8 tools/archive_cli.py list --en
    python -X utf8 tools/archive_cli.py plan S6_3kog_2880
    python -X utf8 tools/archive_cli.py install S6_3kog_2880 --port COM3 --dry-run
    python -X utf8 tools/archive_cli.py install S14_raw14bit_photo --port COM3

模块分两类：function（功能激活：ProRes 菜单、0% NR/锐化、静态画质、蓝牙闪光灯等）
与 video（视频制式：3K Open Gate、6K/4K CinemaScope、HFR、H.264 4:2:2 等）。
只做 RAM-only eq/ed 写入：EEPROM 禁区与可写窗口逐条离线校验，绝不写 Flash。
"""
from __future__ import annotations
import argparse, base64, json, os, re, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
PAYLOAD = os.path.join(ROOT, "dist", "web", "payload.js")
if HERE not in sys.path: sys.path.insert(0, HERE)

TXT = {
 "zh": {"title":"LUMIX DC-S9 已过实拍模块激活器（CLI）", "fn":"功能激活", "video":"视频制式", "id":"ID", "name":"名称", "ops":"条数", "author":"作者", "unknown":"未知模块", "gatt":"bt_flash_gatt 是运行期动态 BLE GATT 热补丁，没有静态写入计划；请按 已过实拍/bt_flash/README.md 在相机端现场抓取特征值后执行。", "dry":"[预演] 不连接相机", "lines":"写入计划", "est":"预计 %.0f 秒（不含整段回读）", "note":"作者归档：作者自述已完成实拍、本仓无独立实测证据，效果自观。", "self":"效果自观（作者注明 / 画质调校主观观感）", "bad":"离线校验失败", "connect":"串口 %s · 相机身份校验…", "fail":"相机身份校验失败：需要进入服务模式的 DC-S9 FW 0210 串口。", "send":"下发 %d 条写操作。写入后请在机内触发相应菜单/切换一次画质；异常时关机取电池 5 秒。", "done":"[OK] 注入完成并整段回读校验通过（纯 RAM，断电即复原）", "mismatch":"[FAIL] %d 个 qword 与期望不符", "hint":"提示：卡模块/蓝牙能力请在断电后重新进入服务模式；中途保持串口与供电稳定。", "verify":"回读校验"},
 "en": {"title":"LUMIX DC-S9 Verified Module Activator (CLI)", "fn":"Feature activation", "video":"Video formats", "id":"ID", "name":"Name", "ops":"Ops", "author":"Author", "unknown":"Unknown module", "gatt":"bt_flash_gatt is a runtime dynamic BLE GATT hot-patch with no static write plan; follow 已过实拍/bt_flash/README.md and capture the characteristic live on camera.", "dry":"[dry-run] camera not touched", "lines":"Write plan", "est":"estimate %.0f s (excluding readback)", "note":"Author-claimed archive: author reports camera-verified; no independent in-repo evidence. Effects are self-observed.", "self":"Self-observed effect (author note / subjective image tuning)", "bad":"Offline check failed", "connect":"Serial %s · camera identity check…", "fail":"Identity check failed: need DC-S9 FW 0210 service-mode serial port.", "send":"Sending %d writes. Trigger the matching menu / quality switch in camera afterwards; hold power off and pull the battery 5 s to revert.", "done":"[OK] Injection complete; full readback matches (RAM only, battery pull restores stock).", "mismatch":"[FAIL] %d qwords differ from expectation", "hint":"Hint: re-enter service mode after a power cycle for card/BLE features; keep serial and power stable.", "verify":"Readback"},
}

def load_payload():
    src = open(PAYLOAD, "r", encoding="utf-8").read()
    m = re.search(r'window\.S9_PAYLOAD\s*=\s*"([^"]+)"', src)
    if not m: raise SystemExit("payload.js: window.S9_PAYLOAD not found; run tools/webgen/_sync_inline.py")
    d = json.loads(zlib.decompress(base64.b64decode(m.group(1)), -15).decode("utf-8"))
    if d.get("schema") != 11: raise SystemExit("payload schema mismatch: %r" % d.get("schema"))
    return d

def pick(a): return a.en if getattr(a, "en", False) else a.zh

def plan_for(d, mid):
    m = next((x for x in d["modules"] if x["id"] == mid), None)
    if not m: raise SystemExit(TXT["zh"]["unknown"] + ": " + mid)
    lines = []
    for o in m["ops"]:
        lo, size, val = o[0], o[1], str(o[2])
        if size not in (4, 8): raise SystemExit("unsupported width %d" % size)
        lines.append(("%s %08x %0*x" % ("eq" if size == 8 else "ed", lo, size * 2, int(val, 16))))
    return m, lines

def check_ops(d, m, lines):
    import mls9txt
    ee_lo = d["ee"][0] + (1 << 32); ee_hi = d["ee"][1] + (1 << 32)
    for i, (o, ln) in enumerate(zip(m["ops"], lines)):
        va = o[0] + (1 << 32); size = o[1]
        if ee_lo <= va <= ee_hi: raise SystemExit(TXT["zh"]["bad"] + " EEPROM #%d 0x%09x" % (i, va))
        mls9txt.check_writable(va, size)
        if va & (size - 1): raise SystemExit(TXT["zh"]["bad"] + " alignment #%d 0x%09x" % (i, va))

def cmd_list(a):
    d = load_payload(); t = TXT["en" if a.en else "zh"]
    print(t["title"], "· v" + d["version"], "· schema", d["schema"])
    for cat in ("function", "video"):
        rows = [m for m in d["modules"] if m["cat"] == cat]
        print("\n== %s (%d) ==" % (t["fn" if cat == "function" else "video"], len(rows)))
        print("%-24s %5s  %-10s %s" % (t["id"], t["ops"], t["author"], t["name"]))
        for m in rows:
            tag = "  *" if m.get("effect_self_observe") else ""
            print("%-24s %5d  %-10s %s%s" % (m["id"], len(m["ops"]), m.get("author", "-"), m["en"] if a.en else m["zh"], tag))
    print("\n* " + TXT["zh"]["self"])
    return 0

def cmd_plan(a):
    d = load_payload(); t = TXT["en" if a.en else "zh"]
    m, lines = plan_for(d, a.module); check_ops(d, m, lines)
    print("[%s] %s · %s · %s · %d ops · ~%.0fs" % (m["cat"], m["id"], m.get("author", "-"), m["en"] if a.en else m["zh"], len(lines), len(lines) / 6.55))
    if m.get("effect_self_observe"): print("NOTE:", TXT["en" if a.en else "zh"]["self"])
    if m.get("note"): print(m["note"])
    print("\n".join(lines))
    return 0

def cmd_install(a):
    d = load_payload(); t = TXT["en" if a.en else "zh"]
    if a.module == "bt_flash_gatt": raise SystemExit(t["gatt"])
    m, lines = plan_for(d, a.module); check_ops(d, m, lines)
    print(t["title"] + " · " + m["id"] + " · " + (m["en"] if a.en else m["zh"]))
    if m.get("author", "").startswith("@blink"): print("NOTE:", TXT["en" if a.en else "zh"]["note"])
    if m.get("effect_self_observe"): print("NOTE:", TXT["en" if a.en else "zh"]["self"])
    print(t["est"] % (len(lines) / 6.55))
    if a.dry_run:
        print(t["dry"]); print(t["lines"] + ":"); print("\n".join(lines)); return 0
    import s9direct
    ops = s9direct.parse_ops(lines)
    if len(ops) != len(lines): raise SystemExit("internal op parse mismatch")
    s9direct.validate(ops)
    c = None
    try:
        c, port = s9direct._open(a.port)
        # identity check mirrors s9direct; abort before any write on wrong model/FW
        try:
            s9direct._check_camera(c, port)
        except SystemExit:
            raise SystemExit(t["fail"])
        print(t["connect"] % port)
        print(t["send"] % len(ops)); c, sent = s9direct._push_ops(c, ops, a.port, lambda s: print(s, flush=True))
        if a.no_verify:
            print("[SKIP] --no-verify"); return 0
        print(t["verify"] + " ...")
        c, bad = s9direct._verify(c, ops, lambda s: print(s, flush=True))
        if bad:
            print(t["mismatch"] % len(bad))
            for qva, got, want, mask in bad[:12]: print("  0x%09x got=0x%016x want=0x%016x mask=0x%016x" % (qva, got, want, mask))
            return 1
        print(t["done"]); print(t["hint"]); return 0
    finally:
        if c is not None:
            try: c.close()
            except Exception: pass

def main():
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
    ap = argparse.ArgumentParser(description="LUMIX DC-S9 verified archive activator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--en", action="store_true"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("plan"); p.add_argument("module"); p.add_argument("--en", action="store_true"); p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("install"); p.add_argument("module"); p.add_argument("--port", default=None); p.add_argument("--dry-run", action="store_true"); p.add_argument("--no-verify", action="store_true"); p.add_argument("--en", action="store_true"); p.set_defaults(fn=cmd_install)
    a = ap.parse_args()
    try: return a.fn(a)
    except Exception as e:
        print("[ERROR]", e, file=sys.stderr); return 2

if __name__ == "__main__": sys.exit(main())
