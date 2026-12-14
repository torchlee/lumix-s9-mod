#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build dist/web/payload.js (schema 11) from the curated 已过实拍/ archive.

Every operation is derived from an archive JSON, never from legacy mlprores/mls9txt
hard-coded packs. Ordering: blob/table bytes -> gates -> pointer last.
Writes are checked against mls9txt.WRITE_RANGES and the EEPROM exclusion window.
"""
import base64, glob, hashlib, json, os, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARCH = os.path.join(ROOT, "已过实拍")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mls9txt  # noqa: E402

# id -> (category, English title, English description)
META = {
 "prores_menu_ram": ("function", "ProRes 422/HQ + All-Intra native menu",
   "Append 42 ProRes 422/HQ entries and 43 200-800M All-Intra entries to the native menus (RAM tables + gates, pointers switched last)."),
 "prores_bank7_4k": ("function", "4K ProRes Bank-7 ring buffer",
   "Patch P09 Preset4 Bank-7 threshold so 4K ProRes and slower cards get a larger recording buffer."),
 "S1_nr0_full": ("function", "True 0% NR & 0% sharpening (video)",
   "28 writes across the ISP chain: temporal/spatial noise reduction and sharpening off. Video only. Switch Photo Style once after install to reload the ISP."),
 "S14_raw14bit_photo": ("function", "True 14-bit RAW stills",
   "Sensor-mode datatable path: 4 qwords select the 14-bit IMX410 readout. Independently photo-verified; no visual self-judgement note."),
 "still_sharp_heo": ("function", "HighEdge-only fine sharpening (still)",
   "Turn off YNR / EdgeNR / SkinLPF / LowEdge and EdgeDotNoise; keep only the HighEdge sharpening path. Effect: judge visually yourself."),
 "still_ltm_micro": ("function", "LTM hardware 3D micro-contrast (still)",
   "LTM_YSBPOF 1.25x / YSBNOF 1.06x written to the LTM registers for local micro-contrast. Effect: judge visually yourself."),
 "still_chroma_rec": ("function", "High-ISO shadow colour recovery (still)",
   "Disable R2Y_ChromaSupp Setup and Tune to retain colour in deep shadows at high ISO. Effect: judge visually yourself."),
 "still_jpeg_q97": ("function", "IM_JPEG super-fine Q97 (still)",
   "Scale the luma/chroma JPEG quantization tables down, floor minimum step at 1 and use exact rounding. Effect: judge visually yourself."),
 "still_jpeg_dezz": ("function", "Dual ZigZag JPEG de-ZigZag fix (still)",
   "Fix the stock double-ZigZag mismatch in the chroma/luma JPEG quantization tables. Effect: judge visually yourself."),
 "bt_flash_ble_fixed": ("function", "Bluetooth flash - fixed-power shutter sync",
   "Shutter hook triggers a BLE flash frame (56-byte minimal trampoline). Needs a BLE lamp; mutually exclusive with the ADI hook. Effect: judge visually yourself."),
 "bt_flash_adi_ttl": ("function", "Bluetooth flash - 0 ms ADI TTL auto",
   "Shutter hook computes TTL distance/exposure telemetry in 0 ms. Needs a compatible ADI lamp; mutually exclusive with the BLE hook. Effect: judge visually yourself."),
 "bt_flash_gatt": ("function", "Bluetooth flash - GATT live hotpatch (advanced Python)",
   "Scans bt_base over the serial shell and injects a 968-byte live payload; not a static qword plan. Use the archived Python tool only."),
 "3k169_120p": ("video", "3K 16:9 2880x1600 @ 119.88p", "Track E/HFR 3K 16:9 custom readout at 100/119.88p (HEVC 10-bit 4:2:0)."),
 "S2_cs6k_25p": ("video", "6K CinemaScope 5952x2512 @ 24/25/30p", "Full-width 6K 2.37:1 CinemaScope readout (HEVC 10-bit 4:2:0)."),
 "S3_cs4k_25p": ("video", "4K/C4K CinemaScope 24/25/30p", "3840x1600 / 4096x1728 CinemaScope readout (HEVC 10-bit 4:2:0)."),
 "S4_cs4k_240": ("video", "4K/C4K CinemaScope 48/50/60p", "High-frame-rate full-width CinemaScope (HEVC 10-bit 4:2:0)."),
 "S5_cs4k_83": ("video", "4K/C4K XPan 8:3 @ 48/50/60p", "3840x1440 / 4096x1536 8:3 full-width XPan readout."),
 "S6_3kog_2880": ("video", "3K Open Gate 2880x1920 @ 48/50/60p", "2x2 binned 12-bit full-frame 3:2 Open Gate; the safe golden mode."),
 "S6_3kog_2880_lv_3to2": ("video", "S6 live-view 3:2 overlay layer", "Patch layer for the S6_3kog_2880 live-view aspect ratio. Install S6 first."),
 "S7_3kog_2976": ("video", "3K Open Gate 2976x1984 @ 48/50/60p", "Exact 6K/2 full-frame square-pixel 3:2 Open Gate (2x2 binning, 12-bit)."),
 "S8_2kog_120p": ("video", "2K Open Gate 1920x1280 @ 100/119.88p", "Full-frame 3:2 high-frame-rate Open Gate (3x3 binning, 11-bit)."),
 "S9_3k_cs_120p": ("video", "3K CinemaScope 2880x1152 @ 100/119.88p", "Full-frame high-frame-rate 3K CinemaScope (11-bit)."),
 "S10_3k_us_120p": ("video", "3K UltraScope 2880x960 @ 100/119.88p", "Full-frame high-frame-rate 3K UltraScope (11-bit)."),
 "S12_3kog_100p": ("video", "3K Open Gate 2880x1920 @ 100.00p", "Flagship full-frame high-frame-rate 3K Open Gate (PAL 100p)."),
 "X422_4K_OG_50p": ("video", "4K Open Gate anamorphic 50p (H.264 10-bit 4:2:2)", "Track X4 encoder-standard 3840x2160 geometry with full 3:2 sensor field; remux with -aspect 3:2."),
 "X422_4K_5994p": ("video", "4K Open Gate anamorphic 59.94p (H.264 10-bit 4:2:2)", "Track X4 NTSC 59.94p variant; remux with -aspect 3:2."),
}
EXCLUDE_DIRS = {"prores_menu_ram"}  # expanded to its two JSON specs


def hx(v):
    return v if isinstance(v, str) else hex(v)


def parse_int(v):
    return int(v, 16) if isinstance(v, str) else int(v)


def check_op(va, size, val):
    if mls9txt.EEPROM_LO <= va <= mls9txt.EEPROM_HI:
        raise SystemExit("EEPROM forbidden: 0x%x" % va)
    if va < mls9txt.WRITE_RANGES[0][0]:
        pass
    mls9txt.check_writable(va, size)
    if size == 8 and va & 7:
        raise SystemExit("unaligned eq 0x%x" % va)
    if size == 4 and va & 3:
        raise SystemExit("unaligned ed 0x%x" % va)
    if val < 0 or val >= (1 << (8 * size)):
        raise SystemExit("value overflow at 0x%x" % va)


def add_op(ops, va, size, val):
    val = parse_int(val)
    check_op(va, size, val)
    ops.append([va - 0x100000000, size, "%0*x" % (size * 2, val)])


def spec_to_module(path, dirname):
    d = json.load(open(path, encoding="utf-8"))
    mid = d.get("id") or os.path.splitext(os.path.basename(path))[0]
    ops = []
    # 1. blobs: raw bytes written as little-endian qwords, zero padded
    for b in d.get("blobs", []):
        vas = parse_int(b["va"]); size = int(b.get("size", b.get("len", 0)))
        raw = None
        if b.get("data_hex"):
            raw = bytes.fromhex(b["data_hex"])
        elif d.get("data_hex"):
            raw = bytes.fromhex(d["data_hex"])
        elif b.get("file"):
            fp = os.path.join(os.path.dirname(path), b["file"])
            if not os.path.exists(fp):
                fp2 = os.path.join(ROOT, "已过实拍", "bt_flash", b["file"])
                fp = fp2 if os.path.exists(fp2) else fp
            if os.path.exists(fp):
                raw = open(fp, "rb").read()
                want = b.get("sha256")
                if want and hashlib.sha256(raw).hexdigest() != want:
                    raise SystemExit("blob sha256 mismatch: " + fp)
        if raw is None:
            raise SystemExit("missing blob data for %s/%s" % (mid, b.get("name")))
        if len(raw) != size:
            raise SystemExit("blob size mismatch %s %s: %d != %d" % (mid, b.get("name"), len(raw), size))
        for off in range(0, size, 8):
            chunk = raw[off:off + 8].ljust(8, b"\0")
            add_op(ops, vas + off, 8, struct.unpack("<Q", chunk)[0])
    # 2. qwords
    for q in d.get("qwords", []):
        va = parse_int(q["va"])
        if "writes" in q:
            # still_*: honour the exact sub-word write plan (ed for a lone u32 half)
            for w in q["writes"]:
                kind = w.get("kind", "qword")
                add_op(ops, parse_int(w["va"]), 4 if kind == "u32" else 8, w["value"])
        elif "width" in q and int(q["width"]) == 32:
            val = q.get("patch_word", q.get("patch"))
            add_op(ops, va, 4, val if not isinstance(val, str) else (int(val, 16) & 0xFFFFFFFF))
        else:
            add_op(ops, va, 8, q.get("patch", q.get("patch_word")))
    return d, mid, ops


def build_modules():
    mods = []
    dirs = sorted([p for p in glob.glob(os.path.join(ARCH, "*")) if os.path.isdir(p)])
    for dd in dirs:
        base = os.path.basename(dd)
        if base == "bt_flash":
            paths = sorted(glob.glob(os.path.join(dd, "*.json")))
        elif base == "prores_menu_ram":
            # table-append order: ProRes first, All-Intra second; each spec self-contained
            paths = [os.path.join(dd, "prores_add.json"), os.path.join(dd, "alli_add.json")]
        else:
            paths = [os.path.join(dd, base + ".json")]
        for path in paths:
            if not os.path.exists(path):
                raise SystemExit("missing spec " + path)
            d, mid, ops = spec_to_module(path, base)
            if base == "prores_menu_ram":
                mid = "prores_menu_ram"
            if mid not in META:
                raise SystemExit("no UI metadata for module " + mid)
            cat, en_name, en_desc = META[mid]
            if mid == "bt_flash_gatt":
                continue  # advanced dynamic tool: documented, never offered as a static write plan
            if base == "prores_menu_ram":
                # gates = all non-pointer qwords; pointers = qwords whose patch == blob VA
                bvas = [parse_int(b["va"]) for b in d.get("blobs", [])]
                gates = []; ptrs = []
                for q in d.get("qwords", []):
                    (ptrs if bvas and parse_int(q.get("patch", "0")) == bvas[0] else gates).append(q)
                ordered = []
                # blob bytes already at front; now gates then pointers (stable)
                for q in gates:
                    ordered.append(q)
                # Rebuild to enforce gates-before-pointers regardless of JSON order.
                bops = [o for o in ops if not any(parse_int(q["va"]) == o[0] + 0x100000000 for q in gates + ptrs)]
                ops = bops[:]
                for q in gates:
                    add_op(ops, parse_int(q["va"]), 8, q["patch"])
                for q in ptrs:
                    add_op(ops, parse_int(q["va"]), 8, q["patch"])
            flags = list(d.get("flags", []))
            is_bt = mid.startswith("bt_flash_")
            item = {
                "id": mid, "dir": base, "cat": cat,
                "name": d.get("name", mid) if not is_bt else en_name,
                "zh": d.get("name", mid) if not is_bt else {
                    "bt_flash_adi_ttl": "蓝牙闪光灯 · ADI TTL 自动测距/曝光（0 ms）",
                    "bt_flash_ble_fixed": "蓝牙闪光灯 · 固定功率快门同步"}.get(mid, en_name),
                "en": en_name, "desc_zh": d.get("summary") or d.get("note", ""), "desc_en": en_desc,
                "flags": flags, "risk": int(d.get("risk", 1)),
                "needs_trigger": ("needs_trigger" in flags) or ("needs_style_reload" in flags),
                "effect_self_observe": (mid.startswith("still_") or is_bt),
                "author": (d.get("provenance") or {}).get("author", ""),
                "ops": ops, "n": len(ops),
            }
            if not item["desc_zh"]:
                item["desc_zh"] = d.get("note", "")[:300]
            # For BT specs the archive summary already ends in 效果自观; force it for certainty.
            if is_bt and "效果自观" not in item["desc_zh"]:
                item["desc_zh"] += "；效果自观"
            if mid.startswith("still_") and "效果自观" not in item["desc_zh"]:
                item["desc_zh"] += "；效果自观"
            mods.append(item)
    # Stable display order
    order = ["prores_menu_ram", "prores_bank7_4k", "S1_nr0_full", "S14_raw14bit_photo",
             "still_sharp_heo", "still_ltm_micro", "still_chroma_rec", "still_jpeg_q97", "still_jpeg_dezz",
             "bt_flash_adi_ttl", "bt_flash_ble_fixed"]
    mods.sort(key=lambda m: (0 if m["cat"] == "function" else 1, order.index(m["id"]) if m["id"] in order else 99, m["id"]))
    # merge the two prores specs under one UI module
    merged = []
    for m in mods:
        if m["dir"] == "prores_menu_ram":
            if merged and merged[-1]["dir"] == "prores_menu_ram":
                merged[-1]["ops"] += m["ops"]; merged[-1]["n"] = len(merged[-1]["ops"]); continue
            m["id"] = "prores_menu_ram"; m["n"] = len(m["ops"])
        merged.append(m)
    return merged


def main():
    mods = build_modules()
    payload = {
        "schema": 11, "version": "1.8.0", "model": "DC-S9", "fw": "0210",
        "wr": [[lo & 0xFFFFFFFF, hi & 0xFFFFFFFF] for lo, hi, _name in mls9txt.WRITE_RANGES],
        "ee": [mls9txt.EEPROM_LO & 0xFFFFFFFF, mls9txt.EEPROM_HI & 0xFFFFFFFF],
        "cats": {"function": {"zh": "功能激活", "en": "Feature activation"},
                 "video": {"zh": "视频制式", "en": "Video formats"}},
        "modules": mods,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    blob = co.compress(raw) + co.flush()
    out = os.path.join(ROOT, "dist", "web", "payload.js")
    text = "/* LUMIX S9 archive payload schema 11 - generated from 已过实拍/ by tools/webgen/_emit_payload.py; do not hand edit */\nwindow.S9_PAYLOAD = \"%s\";\n" % base64.b64encode(blob).decode()
    open(out, "w", encoding="utf-8", newline="\n").write(text)
    print("payload: %d bytes raw, %d bytes compressed, %d modules" % (len(raw), len(blob), len(mods)))
    for m in mods:
        print("  %-10s %-24s %3d ops  %s" % (m["cat"], m["id"], m["n"], "/".join(m["flags"])))


if __name__ == "__main__":
    main()
