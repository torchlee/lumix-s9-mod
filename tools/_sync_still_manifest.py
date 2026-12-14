#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_sync_still_manifest.py —— 把 已过实拍/still_* 模块同步进 data/verified_modes_manifest.json。

只做追加/更新，不删除任何既有条目。version 递增，version_notes 追加一行。

用法：
    python -X utf8 tools/_sync_still_manifest.py            # 同步
    python -X utf8 tools/_sync_still_manifest.py --check    # 只比对，不写
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ARCH = os.path.join(ROOT, "已过实拍")
MANIFEST = os.path.join(ROOT, "data", "verified_modes_manifest.json")

# 模块 id -> manifest 里的 track / status / 额外字段
META = {
    "still_sharp_heo": {
        "track": "Track S: Still Image / R2Y Sharpness & Noise Reduction",
        "status": "PASS_STILL_R2Y_HIGHEDGE_ONLY",
        "extra": {
            "root_cause": "静态 R2Y 链同时跑 YNR/EdgeNR/SkinLPF/低中频边缘提取/边缘点噪声，硬边因此出现白色描边与暗晕；只保留 HighEdge 提取即可去掉白边而保住锐度。",
            "overlap": "与 S1_nr0_full 的 28 站点同址同值 8 点（4 条字面相同 + 4 条多 _OFF 后缀）；S1 full 在场时这 8 点已 patched，restore 会一并撤掉。",
        },
    },
    "still_ltm_micro": {
        "track": "Track S: Still Image / LTM Micro-Contrast",
        "status": "PASS_STILL_LTM_MICRO_CONTRAST",
        "extra": {
            "root_cause": "LTM 的亮部/暗部微反差系数被原厂常量压在 0.5x；抬到 320（1.25x）/ 272（1.06x）并常驻 P06 后，中间调立体感恢复。",
            "overlap": "6 个 qword 均不在 S1_nr0_full 的 28 站点内，也不在 photo_safe 中。",
        },
    },
    "still_chroma_rec": {
        "track": "Track S: Still Image / Chroma Suppression",
        "status": "PASS_STILL_CHROMA_RECOVERY",
        "extra": {
            "root_cause": "R2Y 链的 ChromaSupp Setup/Tune 在高 ISO 下把暗部色度抹平；停用两项后暗部彩色层次回来。设备代码语义是「关闭两项 ChromaSupp」，「暗部色彩恢复」是功效层面的描述。",
            "overlap": "2 条与 S1_nr0_full 的 photo_safe 同址同值（字面少 _OFF 后缀），可幂等叠加。",
        },
    },
    "still_jpeg_q97": {
        "track": "Track S: Still Image / JPEG Quantization",
        "status": "PASS_STILL_JPEG_Q97",
        "extra": {
            "root_cause": "IM_JPEG 编码器量化表按原厂常量缩放，高频步长偏大；整体缩半并加精确四舍五入后，等效 Q96-97。",
            "overlap": "3 个 qword 均不在 S1_nr0_full 的 28 站点内；与 still_jpeg_dezz 地址不重叠，强烈建议联合安装。",
        },
    },
    "still_jpeg_dezz": {
        "track": "Track S: Still Image / JPEG ZigZag Mapping",
        "status": "PASS_STILL_JPEG_DEZZ",
        "extra": {
            "root_cause": "IM_JPEG 量化表索引被 ZigZag 两次，导致块内系数错位；重映射 Chrm 58 条 + Luma 51 条索引后恢复正确映射。",
            "overlap": "与 S1_nr0_full / photo_safe 无重叠；与 still_jpeg_q97 地址不重叠，建议联合安装。",
        },
    },
}

ORDER = ["still_sharp_heo", "still_ltm_micro", "still_chroma_rec",
         "still_jpeg_q97", "still_jpeg_dezz"]


def load_module(sid: str) -> dict:
    p = os.path.join(ARCH, sid, sid + ".json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def build_entry(sid: str) -> dict:
    spec = load_module(sid)
    meta = META[sid]
    qps = []
    for q in spec["qwords"]:
        item = {
            "va": q["va"],
            "stock": q["stock"],
            "patch": q["patch"],
            "part": q.get("part", "?"),
            "name": q.get("name", ""),
            "write_mode": q.get("write_mode"),
        }
        if q.get("write_mode") != "qword":
            item["writes"] = q.get("writes")
        qps.append(item)
    n_w = sum(len(q.get("writes") or []) for q in spec["qwords"])
    modes = sorted({q.get("write_mode") for q in spec["qwords"]})
    ent = {
        "stage_id": sid,
        "track": meta["track"],
        "tool": "已过实拍/%s/%s.py" % (sid, sid),
        "status": meta["status"],
        "summary": "%s（%d qword / %d 写入点，写宽 %s）。%s"
                   % (spec["name"], len(spec["qwords"]), n_w, "/".join(modes), spec["summary"]),
        "evidence_clips": [],
        "qword_patches": qps,
        "root_cause": meta["extra"]["root_cause"],
        "verified_on": "2026-12-15",
        "baseline": "纯原厂基线，注入前全部写入点真机回读均为 stock，未叠加 S1_nr0_full / photo_safe",
        "acceptance_criteria": spec["semantics"]["acceptance_criteria"],
        "risk": spec["semantics"]["risk"],
        "post_action": spec["semantics"]["post_action"],
        "idempotency": spec["semantics"]["idempotency"],
        "overlap": meta["extra"]["overlap"],
        "write_width_note": "源数据是 32 位半字 edit；单半字 qword 用 ed 半字写，两半都覆盖的 qword 才固化 eq 整写。"
                            "与 S14_raw14bit_photo 的整 qword 写形态不同。",
        "archived_at": "已过实拍/%s/" % sid,
    }
    return ent


def main() -> int:
    ap = argparse.ArgumentParser(description="同步 still_* 模块进 verified_modes_manifest.json")
    ap.add_argument("--check", action="store_true", help="只比对，不写盘")
    a = ap.parse_args()

    with open(MANIFEST, encoding="utf-8") as f:
        man = json.load(f)

    have = {s["stage_id"] for s in man["verified_pass_stages"]}
    new_entries = []
    for sid in ORDER:
        ent = build_entry(sid)
        if sid in have:
            idx = next(i for i, s in enumerate(man["verified_pass_stages"])
                       if s["stage_id"] == sid)
            man["verified_pass_stages"][idx] = ent
            print("[UPDATE] %s" % sid)
        else:
            new_entries.append(ent)
            print("[ADD]    %s" % sid)

    man["verified_pass_stages"].extend(new_entries)
    n = len(man["verified_pass_stages"])

    if new_entries and not a.check:
        old_ver = man.get("version", "v1.0.0")
        try:
            major, minor, patch = old_ver.lstrip("v").split(".")
            man["version"] = "v%s.%d.0" % (major, int(minor) + 1)
        except Exception:
            man["version"] = old_ver
        man["archived_at"] = "2026-12-15T01:35:00+08:00"
        n_q = sum(len(s.get("qword_patches") or [])
                  for s in man["verified_pass_stages"] if s["stage_id"] in ORDER)
        note = ("%s (2026-12-15): 静态画质 5 组升格为已过实拍 —— still_sharp_heo / still_ltm_micro / "
                "still_chroma_rec / still_jpeg_q97 / still_jpeg_dezz（共 %d qword），真机实拍确认。"
                "这 5 组源数据是 32 位半字 edit，单半字 qword 必须用 ed 半字写，两半都覆盖的 qword 才固化 eq。"
                "模块归档于 已过实拍/still_*/。"
                % (man["version"], n_q))
        vn = man.get("version_notes")
        if isinstance(vn, list):
            vn.append(note)
        else:
            man["version_notes"] = (vn + "\n" + note) if vn else note

    print("verified_pass_stages: %d" % n)
    if a.check:
        print("[CHECK] 未写盘")
        return 0

    with open(MANIFEST, "w", encoding="utf-8", newline="\n") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("已写入 %s（version=%s）" % (MANIFEST, man.get("version")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
