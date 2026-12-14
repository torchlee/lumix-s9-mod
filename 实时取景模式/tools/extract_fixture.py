# -*- coding: utf-8 -*-
"""只读提取 XPan 取证 fixture（不写相机、不改任何已验证文件）。

用法：
    python -X utf8 tools/extract_fixture.py

输入：magiclumix-re 的 res/card/S9MENU4.BIN（只读）。
输出：fixtures/xpan_forensics.json

注意：反汇编地址是 payload 相对，文件偏移 = payload + 0x40。
"""
from __future__ import annotations

import io
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_BIN = r"D:/DSH/work/magiclumix-re/res/card/S9MENU4.BIN"

HEADER_LEN = 0x40


def load(path: str = DEFAULT_BIN) -> bytes:
    with io.open(path, "rb") as fh:
        return fh.read()


def u32(data: bytes, payload_off: int) -> int:
    return struct.unpack_from("<I", data, payload_off + HEADER_LEN)[0]


def u64(data: bytes, payload_off: int) -> int:
    return struct.unpack_from("<Q", data, payload_off + HEADER_LEN)[0]


def extract_all(data: bytes) -> dict:
    out: dict = {}

    out["file_size"] = len(data)
    out["header"] = {
        "magic": data[0:4].decode("ascii", "replace"),
        "payload_len": struct.unpack_from("<I", data, 4)[0],
        "checksum": "0x%08X" % struct.unpack_from("<I", data, 8)[0],
        "f4": "0x%X" % struct.unpack_from("<I", data, 0x0C)[0],
        "f5_runtime_flag": "0x%X" % struct.unpack_from("<I", data, 0x10)[0],
        "f6": "0x%X" % struct.unpack_from("<I", data, 0x14)[0],
        "f7": "0x%X" % struct.unpack_from("<I", data, 0x18)[0],
        "tag_0x20": data[0x20:0x24].decode("ascii", "replace"),
        "u32_0x30": struct.unpack_from("<I", data, 0x30)[0],
        "fw_tag_0x34": "0x%X" % struct.unpack_from("<I", data, 0x34)[0],
        "tag_0x3c": data[0x3C:0x40].decode("ascii", "replace"),
    }

    # 6 个恢复指针（字面量池）→ 钩子地址
    resume = []
    for off in (0x750, 0x758, 0x760, 0x768, 0x770, 0x778):
        v = u64(data, off)
        resume.append({"pool_payload": "0x%x" % off,
                       "resume": "0x%08X" % v,
                       "hook": "0x%08X" % (v - 4)})
    out["resume_pointers"] = resume

    # 10 字钩子表
    hooks = []
    for i in range(10):
        base = 0xE318 + 0x18 * i
        addr, orig, pad, tgt = struct.unpack_from("<QIIQ", data, base + HEADER_LEN)
        hooks.append({"index": i,
                      "hook": "0x%08X" % addr,
                      "expect": "0x%08X" % orig,
                      "pad": "0x%08X" % pad,
                      "target_in_file": "0x%x" % tgt})
    out["hook_table"] = hooks

    # 判据常量
    out["predicate_constants"] = {
        "0xc1f0": u32(data, 0xC1F0),
        "0xc1f4": u32(data, 0xC1F4),
        "0xc1f8": u32(data, 0xC1F8),
        "0xc1fc": u32(data, 0xC1FC),
    }

    # 24 qword 表（body 0x0670 的 memcpy 源）与 117 qword 表（body 0x070c）
    out["table_24q_payload_0xa5d0"] = ["0x%016X" % u64(data, 0xA5D0 + 8 * i) for i in range(24)]
    out["table_117q_payload_0xbaa0_sha_note"] = "936 bytes at payload 0xbaa0; not embedded"

    # 4 条模式记录（每条 0xF0）。
    # 注意：记录基址是【文件偏移】（不是 payload 相对），tag 在 +0x0C 且是
    # 大端 ASCII（文件里存的是 b'#X9S'，反序读才是 "S9X#"）。
    records = []
    for base, tag in ((0xDDF0, "S9X#"), (0xDEE0, "S9X)"), (0xDFD0, "S9X%"), (0xE0C0, "S9X$")):
        raw_tag = data[base + 0x0C:base + 0x10][::-1].decode("ascii", "replace")
        rec = {"tag": tag, "file_offset": "0x%x", "tag_readback": raw_tag}
        rec["file_offset"] = "0x%x" % base
        for name, delta in (("fps", 0x14), ("mode_key", 0x18), ("field_1c", 0x1C),
                            ("geometry_key", 0x20), ("field_2c", 0x2C),
                            ("u32_30", 0x30), ("u32_34", 0x34), ("u32_38", 0x38),
                            ("u32_98", 0x98), ("u32_9c", 0x9C), ("u32_a0", 0xA0),
                            ("u32_a4", 0xA4), ("a8", 0xA8), ("ac", 0xAC), ("b0", 0xB0),
                            ("b4", 0xB4), ("c0", 0xC0), ("d4", 0xD4), ("d8", 0xD8),
                            ("e0", 0xE0)):
            rec[name] = struct.unpack_from("<I", data, base + delta)[0]
        for name, delta in (("fw_addr_78", 0x78), ("fw_addr_80", 0x80),
                            ("fw_addr_88", 0x88), ("fw_addr_90", 0x90)):
            rec[name] = "0x%08X" % struct.unpack_from("<Q", data, base + delta)[0]
        rec["label_dc"] = data[base + 0xDC:base + 0xDF].decode("ascii", "replace")
        records.append(rec)
    out["mode_records"] = records
    out["mode_records_note"] = (
        "基址是文件偏移（不是 payload 相对）；tag 在 +0x0C 存的是大端 ASCII，"
        "文件字节 b'#X9S' 反序读才是 'S9X#'。")

    # 12 条件 LV 门读的 6 个固件状态地址 + 返回地址锚点
    out["lv_gate"] = {
        "return_address_anchor": "0x11E8ACCAC",
        "state_addrs": {
            "0x11644B870": "u32 == 1",
            "0x116528928": "u16 == 314",
            "0x116527E42": "u8 == 6",
            "0x116524462": "u8 == 5",
            "0x116AECE39": "u8 == 5",
            "0x116524466": "u16 == 0x900",
        },
        "note": "另有第二处 u16 也必须 == 0x900（payload 0xcc0 指向，尚未钉死绝对地址）",
    }

    # 5 组会话空闲门
    out["idle_gates"] = [
        "0x115951D88", "0x115951D8C", "0x115952FF0", "0x115952FF4",
        "0x115954258", "0x11595425C", "0x1159554C0", "0x1159554C4",
        "0x115956728", "0x11595672C",
    ]

    # XPan 完全不碰的地址（与 lumix-s9-mod LV 链对照）
    out["untouched_lv_chain"] = [
        "0x11CC85D6C", "0x11CC85D74", "0x11CC85DC4", "0x11CC85DCC",
        "0x11CC5FA74..0x11CC5FAA4",
        "0x11CB97AE0", "0x11CB963C0", "0x11CC993DC",
        "0x11E3E1798", "0x11E3D7814", "0x11E3D7820",
        "0x11CA86E88", "0x11CA88A50", "0x11CA92E00", "0x11CA968E0",
        "0x11CB953E0", "0x11CBA9708", "0x11CC62DC0",
        "0x11CA8E134", "0x11CA8E13C", "0x11CA8E0E4",
        "0x11E3CD960", "0x11E3F58C0", "0x11EE172D4..0x11EE1742C",
        "0x11E5B6000", "0x11CBE9EFC",
    ]
    out["evidence"] = "A"
    out["source"] = DEFAULT_BIN
    return out


def main() -> int:
    data = load()
    out = extract_all(data)
    os.makedirs(os.path.join(ROOT, "fixtures"), exist_ok=True)
    dst = os.path.join(ROOT, "fixtures", "xpan_forensics.json")
    with io.open(dst, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    print("wrote %s (%d bytes source)" % (dst, len(data)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())