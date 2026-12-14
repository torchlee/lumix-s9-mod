#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_from_bse.py —— 把 BSE 仓库的 prores_add / alli_menu 插件提取成独立模块数据（一次性取数工具）。

    python -X utf8 prores_menu_ram/extract_from_bse.py \
        --registry D:/DSH/work/lumix-s9-bse/plugins/registry.json

产物（与本脚本同目录）：
    prores_add.json / prores_add_blob.bin      13 个 qword + 80 B 格式表
    alli_add.json   / alli_menu_table.bin      4 个 qword + 2240 B 菜单表

字段名 qwords / blobs 沿用 BSE registry，便于逐条追溯。
运行期（selftest / status / apply / unlock / verify / restore）不需要本脚本，也不需要 BSE 仓库。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# 语义注释：只标注已经核对过的事实（地址 / 指令形态 / 与本仓机制的等价关系），不写未验证的推测。
PRORES_ENRICH = {
    0x11C99E7D0: ("prores_sizegate_fmt9", "P06",
                  "ProRes 尺寸门禁：cmp w0,#4 → cmp w0,#8（立即数字段 4→8）"),
    0x11C99E7F8: ("prores_sizegate_alt", "P06",
                  "备用尺寸门禁：同为 cmp w0,#4 → cmp w0,#8"),
    0x11F0ED7F8: ("prores_bank7_4k", "P09",
                  "Bank-7 4K 闸门：高 32 位（+4）的 csel(0x1A800021) 改 nop(0xD503201F)"),
}

PRORES_SEMANTICS = {
    "stock_table_va": "0x10F9FEF20",
    "stock_table_part": "P05（文件偏移 0xD9120）",
    "stock_table_entries": ["0x0004000B", "0x00040005", "0x00040006", "0x0000FFFF"],
    "entry_layout": "16 B 一条；首 qword = 0x0004_00XX（XX = 格式 ID），后 8 B 为 0；0x0000FFFF = 结束项",
    "format_ids": {"0x000B": "MP4 Lite", "0x0009": "ProRes"},
    "added_entry": "0x00040009（ProRes）追加为第 4 项，槽 0 仍是 MP4 Lite",
    "mechanism": "整段格式表复制到 RAM scratch 0x11E5B5F00 并追加一项，再把 10 个指向原表的指针改指新表",
    "vs_mlunlock": "mlunlock_s9 的 prores_fmt_slot 是原地替换（0x10F9FEF20 的 0x0004000B → 0x00040009，会顶掉 MP4 Lite）；本模块是追加。两者都决定格式表来源：apply 本模块后 fmt_slot 的效果被指针改指屏蔽，restore 后恢复。",
    "gates_shared": "3 个闸门与 mlunlock_s9 的 prores_sizegate_fmt9 / prores_sizegate_alt / prores_bank7_4k 同址同值，可与 gates/daily 包叠加（apply 预检把已是 PATCHED 视为通过）",
    "trigger": "needs_trigger：写完需要在相机菜单里切一次录制格式（或退出重进菜单）让 UI 重读格式表",
}

ALLI_ENRICH = {
    0x11C99E810: ("alli_rate_gate_1", "P06",
                  "All-Intra 菜单门禁：cmp w0,#799 → cmp w0,#4095"),
    0x11C9A06E0: ("alli_rate_gate_2", "P06",
                  "All-Intra 录制门禁：cmp w0,#799 → cmp w0,#4095"),
    0x11C44BA70: ("menu_ptr_builder", "P06",
                  "菜单表指针（builder）：原厂 0x10FA00FB0 → RAM 表 0x11E5B4000"),
    0x11C93F298: ("menu_ptr_wl", "P06",
                  "菜单表指针（wl）：原厂 0x10FA00FB0 → RAM 表 0x11E5B4000"),
}

ALLI_SEMANTICS = {
    "stock_table_va": "0x10FA00FB0",
    "stock_table_part": "P05",
    "stock_rows": 142,
    "row_layout": "12 B 一行（<III：qid, 6, freq）；表尾 0x0000FFFF 终止行，整体补齐到 16 B",
    "added_rows": "43 行 All-Intra（对应 mlunlock_s9.ALLI_APPEND_ROWS）",
    "table_size": "142×12 + 43×12 + 12 = 2232 B，补齐到 2240 B（140 个 16 B 槽）",
    "mechanism": "原厂菜单表整段复制到 RAM scratch 0x11E5B4000 并追加 43 行 All-I，再把 2 个指向原表的指针改指新表；另带 2 个 All-Intra 速率门禁（cmp w0,#799 → cmp w0,#4095）",
    "equivalence": "与本仓 mls9txt.menu_table_blob()（S9_MENU 包）逐字节一致；2 个门禁与 mlunlock_s9 的 alli_rate_gate_1 / alli_rate_gate_2 同址同值；2 个指针就是 MENU_PTR_BUILDER_VA / MENU_PTR_WL_VA",
    "vs_mod_packs": "与 s9direct install --pack menu|daily 用的是同一张表、同两个指针、同两个门禁，apply 幂等（预检把已是 PATCHED、表已是本表视为通过）",
    "on_camera": "BSE 台账：All-I 43 档出现在 MOV 录制质量列表底部，没有独立 All-Intra 格式项——这是预期形态",
    "trigger": "needs_trigger：写完需要切一次菜单（或退出重进菜单）让 UI 重读菜单表",
}

PLUGINS = [
    {"id": "prores_add", "json": "prores_add.json", "bin": "prores_add_blob.bin",
     "enrich": PRORES_ENRICH, "semantics": PRORES_SEMANTICS,
     "order": ["blob", "gates", "pointers"],
     "blob_name": "fmt_table_ram",
     "blob_desc": "新格式表：原厂 3 项 + ProRes(0x00040009) + 结束项 = 5 条 × 16 B = 80 B",
     "verified": "13 个 qword 的 stock 值与分区05/06/09 镜像逐字节一致（0 处不符）",
     "on_camera": "BSE 台账第 10 轮：APPLY applied=10 skipped=3 errors=0；切一次录制格式后 MP4 Lite 与 ProRes 并存（实机确认）"},
    {"id": "alli_menu", "json": "alli_add.json", "bin": "alli_menu_table.bin",
     "enrich": ALLI_ENRICH, "semantics": ALLI_SEMANTICS,
     "order": ["table", "gates", "pointers"],
     "blob_name": "menu_table_ram",
     "blob_desc": "新菜单表：142 原厂行 + 43 All-I 行 + 0xFFFF 终止行，12 B/行，补齐到 2240 B",
     "verified": "4 个 qword 的 stock 值与分区06 镜像逐字节一致；表与 mls9txt.menu_table_blob() 逐字节一致",
     "on_camera": "BSE 台账：apply alli_menu applied=4；All-I 43 档出现在 MOV 录制质量列表底部（实机确认）"},
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default="D:/DSH/work/lumix-s9-bse/plugins/registry.json")
    ap.add_argument("--only", default=None, help="只提取某个插件 id（prores_add / alli_menu）")
    a = ap.parse_args()

    with open(a.registry, encoding="utf-8") as f:
        reg = json.load(f)
    by_id = {p["id"]: p for p in reg["plugins"]}

    for cfg in PLUGINS:
        if a.only and cfg["id"] != a.only:
            continue
        src = by_id.get(cfg["id"])
        if src is None:
            raise SystemExit("在 %s 里找不到 id=%s 的插件" % (a.registry, cfg["id"]))

        blob_va = int(src["blobs"][0]["va"], 16)
        qwords = []
        for q in src["qwords"]:
            va = int(q["va"], 16)
            name, part, desc = cfg["enrich"].get(
                va, ("ptr", None, "指针：原厂表 → RAM 新表 0x%09X" % blob_va))
            item = {"va": q["va"], "stock": q["stock"], "patch": q["patch"],
                    "flags": q.get("flags", []), "name": name, "desc": desc}
            if part:
                item["part"] = part
            qwords.append(item)

        data = bytes.fromhex(src["blobs"][0]["data_hex"])
        blob = {"va": src["blobs"][0]["va"], "len": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "data_hex": src["blobs"][0]["data_hex"],
                "name": cfg["blob_name"], "desc": cfg["blob_desc"]}

        out = {
            "id": src["id"], "name": src["name"], "note": src["note"],
            "group": src["group"], "risk": src["risk"], "flags": src["flags"],
            "firmware": "DC-S9 MC8259 FW 0210",
            "order": cfg["order"],
            "provenance": {
                "source": a.registry.replace("\\", "/"),
                "selector": "plugins[].id == '%s'" % cfg["id"],
                "extracted_by": "prores_menu_ram/extract_from_bse.py",
                "field_names": "qwords/blobs 沿用 BSE registry；name/desc/part/semantics/provenance 为本模块补充",
                "verified_offline": cfg["verified"],
                "on_camera": cfg["on_camera"],
            },
            "semantics": cfg["semantics"],
            "qwords": qwords,
            "blobs": [blob],
        }

        json_path = os.path.join(HERE, cfg["json"])
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print("写出 %s（%d 个 qword + %d B blob）" % (json_path, len(qwords), len(data)))
        if cfg["bin"]:
            bin_path = os.path.join(HERE, cfg["bin"])
            with open(bin_path, "wb") as f:
                f.write(data)
            print("写出 %s（sha256=%s）" % (bin_path, blob["sha256"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
