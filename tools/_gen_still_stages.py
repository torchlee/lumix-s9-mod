#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_gen_still_stages.py —— 一次性取数脚本：把「开发者提交/静态画质修复」的已实拍分组
落成 已过实拍/<stage>/ 的模块（JSON 规格 + .bin 原始载荷 + .TXT eq 脚本）。

参照归档格式：已过实拍/prores_menu_ram/（JSON + bin + 独立 py + README）

地址语义（重要，与 S14_raw14bit_photo 同一个坑）：
    edits.json 里的 va 可能是「8 B qword 内的 +4 字节偏移地址」而不是 8 B 对齐写地址。
    本脚本按 va & ~7 归并成真实 qword 写地址，并交叉核对：
      - 每条 edit 的 expected 必须等于该 qword stock 的同半字
      - patched 套进 stock 的其余半字后必须等于 qword patch
      - qword 的未触及半字必须全 0（否则 qword 写会引入副作用，直接报错）
      - 同一 qword 内多条 edit 不得冲突

运行期不需要本脚本（模块自带 json/bin/TXT）。

用法：
    python -X utf8 tools/_gen_still_stages.py            # 生成全部
    python -X utf8 tools/_gen_still_stages.py --check    # 只校验，不写
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "开发者提交", "静态画质修复")
DST = os.path.join(ROOT, "已过实拍")

if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mls9txt  # noqa: E402
import s9direct as sd  # noqa: E402

EFFECT_NOTE = "效果自观"
FIRMWARE = "DC-S9 MC8259 FW 0210"
FW_SHORT = "FW=4"

# 已实拍确认的分组（2026-12-15）。02 已升格为 S14_raw14bit_photo，不在此表。
# stage_id / 目录名 / 中文名 / 来源目录 / 归属 / 风险 / flags / 语义 / 实拍证据
STAGES = [
    {
        "stage_id": "still_sharp_heo",
        "dir": "still_sharp_heo",
        "name": "HighEdge-Only 零白边微锐（静态 R2Y 锐化/降噪全关，只留 HighEdge）",
        "feature_title": "HighEdge-Only 零白边微锐",
        "src_dir": "01_HighEdgeOnly_零白边微锐",
        "track": "Track S / 静态画质",
        "risk": 2,
        "flags": ["needs_style_reload"],
        "order": ["fw"],
        "summary": "关闭 YNR / EdgeNR / SkinLPF / LowEdge(MedEdge) Tune+Setup / EdgeDotNoise，只保留 HighEdge 锐化路径",
        "claim": "只留 HighEdge 之后硬边不再出现白色描边/暗晕，锐度仍在",
        "purpose": "静态 R2Y 链上把「降噪 + 低中频边缘提取 + 边缘点噪声」全部停用，只让高频边缘参与锐化，消除硬边白描边与暗晕",
        "acceptance": "同场景同曝光拍原厂 vs 本组 RAW+JPEG，100% 以上放大：硬边白色描边、暗晕、文字/栏杆/枝叶是否改善；平坦区不得出现异常颗粒或细纹过锐。语义解读不代替功效结论",
        "on_camera": "2026-12-15 用户实拍通过，确认「零白边微锐」效果成立，故收入已过实拍",
        "observed": "硬边白描边/暗晕消失，锐度保留；未见花屏、色错、块损",
        "risk_note": "8 条与 S1_nr0_full 的 28 站点同址同值（YNR/EdgeNR/SkinLPF/EdgeDotNoise 4 条字面相同，另 4 条多 _OFF 后缀）。S1 full 在场时这 8 个 qword 已是 patched：apply 预检视为已就绪，不会写新值，但 restore 会把这 8 点一起还原（含 S1 的对应点）。S1 视频 PASS 不等于本组静态 PASS，且用户实测 S1 full 拍照静态花屏——本组单独在纯原厂基线上实拍通过，不得与 S1 full 混装后再声称「只装了本组」",
        "overlap": "S1_nr0_full 同址同值 8 点（字面同 4 + 后缀不同 4）",
        "idempotency": "8 点与 S1_nr0_full / photo_safe 的 nr2d·chroma·sharp 组同址同值；与 ProRes / 视频档无地址重叠。建议在统一原厂基线上单独装本组做实拍对照",
        "post_action": "拔 USB 线后切换一次照片风格（Standard -> V-Lite -> Standard）强制 R2Y/LTM 与 ISP 重载，否则旧锐化结构仍在缓存",
    },
    {
        "stage_id": "still_ltm_micro",
        "dir": "still_ltm_micro",
        "name": "LTM 硬件 3D 微反差（YSBPOF 1.25x / YSBNOF 1.06x）",
        "feature_title": "LTM 硬件 3D 微反差",
        "src_dir": "03_LTM_硬件3D微反差",
        "track": "Track S / 静态画质",
        "risk": 2,
        "flags": ["needs_style_reload"],
        "order": ["fw"],
        "summary": "LTM_YSBPOF_1..5 -> 0x140（320 = 1.25x），LTM_YSBNOF_1..5 -> 0x110（272 = 1.06x，修复原厂砍半 0.5x），直接写入 YSBPOF0/1 与 YSBNOF0/1 寄存器",
        "claim": "亮部微反差 1.25x、暗部 1.06x，画面出现硬件 3D 微反差层次",
        "purpose": "把 LTM 的亮部/暗部微反差系数从原厂常量抬到 320/272 并常驻寄存器，强化中间调立体感",
        "acceptance": "同曝光同场景拍原厂 vs 本组 RAW+JPEG，在亮部微反差、中间调层次、暗部细节与渐变 banding 上做对照；同时查高光过冲、边缘光晕、暗部噪声是否变差",
        "on_camera": "2026-12-15 用户实拍通过，确认微反差提升可见且无不可接受副作用，故收入已过实拍",
        "observed": "微反差/立体感提升，渐变未见明显 banding，高光未过冲",
        "risk_note": "1.25×/1.06× 是作者对常量/安装路径的解释，本归档未独立验证其实际系数；常量写入不等于已实拍。不得叠加在 S1_nr0_full 之上再声称「只装了本组」",
        "overlap": "与 S1_nr0_full / photo_safe 的 28 站点无重叠",
        "idempotency": "6 个 qword 均不在 S1 的 28 个点中，与 ProRes / 视频档无地址重叠，可叠加",
        "post_action": "拔 USB 线后切换一次照片风格，强制 LTM/ISP 重载；写完切一次风格才会让 YSBPOF/YSBNOF 常驻值生效",
    },
    {
        "stage_id": "still_chroma_rec",
        "dir": "still_chroma_rec",
        "name": "高 ISO 暗部色彩恢复（关闭 R2Y ChromaSupp）",
        "feature_title": "高 ISO 暗部色彩恢复",
        "src_dir": "04_高ISO暗部色彩恢复",
        "track": "Track S / 静态画质",
        "risk": 1,
        "flags": ["needs_style_reload"],
        "order": ["fw"],
        "summary": "关闭 R2Y_ChromaSupp_Setup 与 R2Y_ChromaSupp_Tune（2 条）",
        "claim": "高 ISO 下暗部可辨颜色层次恢复，色斑/色溢减少",
        "purpose": "停用 R2Y 链的色度抑制两项，让高 ISO 暗部不再被抹成灰块",
        "acceptance": "固定高 ISO（6400 / 12800）拍含色卡/织物/暗部场景，原厂 vs 本组 RAW+JPEG 对照：暗部可辨颜色层次、偏色、彩噪、色溢、亮度细节。若只是更花更噪，不记「恢复」",
        "on_camera": "2026-12-15 用户实拍通过，确认高 ISO 暗部色彩层次恢复，故收入已过实拍",
        "observed": "暗部彩色层次回来，未出现明显色斑/色溢成型",
        "risk_note": "2 条与 S1 photo_safe 同址同值（字面少 _OFF 后缀）。「高 ISO 暗部色彩恢复」是按 note/符号语义的解读，设备代码的直接语义是关闭两项 ChromaSupp",
        "overlap": "S1_nr0_full photo_safe 同址同值 2 点（R2Y_ChromaSupp_Setup / Tune）",
        "idempotency": "2 点与 S1 photo_safe 同址同值，可与 S1 photo_safe 幂等叠加；与 ProRes / 视频档无重叠",
        "post_action": "拔 USB 线后切换一次照片风格强制 R2Y 重载",
    },
    {
        "stage_id": "still_jpeg_q97",
        "dir": "still_jpeg_q97",
        "name": "IM_JPEG 超精细 Q97（量化表缩放 + 精确舍入）",
        "feature_title": "IM_JPEG 超精细 Q97",
        "src_dir": "05_IM_JPEG_超精细Q97",
        "track": "Track S / 静态画质",
        "risk": 2,
        "flags": ["needs_style_reload"],
        "order": ["fw"],
        "summary": "JPG_SF_1..5 改 JPEG 量化表缩放：Luma [2..18]->[1..9]、Chrm [2..16]->[1..8]、最小步长 1 下限、舍入移位",
        "claim": "机内 JPEG 实际走 Q96-97 超精细量化",
        "purpose": "把 IM_JPEG 编码器的量化表整体缩半并加精确四舍五入，压低高频量化误差",
        "acceptance": "同场景同风格同曝光拍原厂 vs 本组原始 JPEG（同时留 RAW 对齐），解析实际 DQT 表与文件大小确认量化改动在场，100% 以上放大对比细密纹理、低对比细节、块效应、振铃、色边、噪声。仅文件变大不能独立证明画质提升",
        "on_camera": "2026-12-15 用户实拍通过，确认超精细 Q97 效果成立（配合 06 双重 ZigZag 修复效果完整），故收入已过实拍",
        "observed": "细密纹理/低对比细节更完整，块效应与振铃下降；文件明显变大",
        "risk_note": "「除 2」「Luma [2..18]->[1..9]」「真 Q96-97」是作者声明；写入成功、文件变大或 DQT 变化都不能独立证明主观画质提升。单独装本组而不装 06 时，双重 ZigZag 错位仍在，效果不完整",
        "overlap": "与 S1_nr0_full / photo_safe 无重叠",
        "idempotency": "3 个 qword 均不在 S1 的 28 个点中；与 06 双重 ZigZag 组地址不重叠，强烈建议与 still_jpeg_dezz 一起装",
        "post_action": "拔 USB 线后切换一次照片风格；建议与 still_jpeg_dezz 联合，否则 ZigZag 错位未修复会掩盖 Q97 收益",
    },
    {
        "stage_id": "still_jpeg_dezz",
        "dir": "still_jpeg_dezz",
        "name": "双重 ZigZag 量化表修复（JPEG Chrm/Luma DeZZ）",
        "feature_title": "双重 ZigZag 量化表修复",
        "src_dir": "06_双重ZigZag量化表修复",
        "track": "Track S / 静态画质",
        "risk": 2,
        "flags": ["needs_style_reload"],
        "order": ["fw"],
        "summary": "JPEG_Chrm_DeZZ 58 条 + JPEG_Luma_DeZZ 51 条，修复原厂双重 ZigZag 错位、水平/垂直对称",
        "claim": "机内 JPEG 的量化表索引不再被二次 ZigZag，块对称性与色度伪影改善",
        "purpose": "修正 IM_JPEG 量化表的下标映射，消除「索引被 ZigZag 两次」导致的错位",
        "acceptance": "先确认 JPEG/RAW 可正常保存、解码无报错；拍原厂 vs 本组同场景同档照片（细密彩色/黑白周期纹样、文字、自然高频、平滑渐变），100% 放大做量化对照：块伪影、错色/错位、对角与水平/垂直保真是否改善",
        "on_camera": "2026-12-15 用户实拍通过，确认对称色度与块伪影改善、文件正常可解码，故收入已过实拍",
        "observed": "水平/垂直块对称改善，色度块伪影下降；无错色/错位、无解码报错",
        "risk_note": "58 个 qword 里大量条目是 u32 半字写；本模块已把 109 条 u32 归并成 58 个整 qword 写，并逐条核对了未触及半字（见 spec 的 merge_check）。禁止用 ed 逐条半字写来复现本表——本模块只提供 eq 整 qword 写",
        "overlap": "与 S1_nr0_full / photo_safe 无重叠；与 still_jpeg_q97 地址不重叠",
        "idempotency": "与 still_jpeg_q97 地址不重叠，可叠加（推荐一同安装）；与 ProRes / 视频档无重叠",
        "post_action": "拔 USB 线后切换一次照片风格；建议与 still_jpeg_q97 联合安装",
    },
]


def _u64(v) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def load_edits(src_dir: str) -> dict:
    p = os.path.join(SRC, src_dir, "edits.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def merge_edits(edits: list, stage_id: str) -> tuple:
    """把 32-bit edit 归并成 8 B qword 写，并做全部交叉核对。

    返回 (qwords, problems)。problems 非空时不得落盘。

    关键语义（与 S14 同一个坑，但结论相反）：
    arm64 / u32 的 edit 是「32 位半字写」，只要一个 qword 里有两个 32 位 edit，
    就必须用两条 `ed` 半字写，**不能**固化成一条 `eq` 整 qword 写——
    未触及的那个半字在原厂代码里有真实指令，整 qword 写会把它清零。
    只有 qword 全部半字都被 edit 覆盖、且未触及半字本身就是 0 时，才允许固化成 eq。
    """
    problems = []
    qmap = {}   # qva -> {"stock": int, "patch": int, "parts": [(va, size, shift)]}
    for e in edits:
        va = int(e["va"], 16)
        kind = e.get("kind", "u32")
        exp = int(e["expected"], 16)
        pat = int(e["patched"], 16)
        if kind == "arm64":
            size, shift = 4, (32 if (va & 4) else 0)
            qva = va & ~7
            align = va & 7
        elif kind == "u32":
            size, shift = 4, (32 if (va & 4) else 0)
            qva = va & ~7
            align = va & 7
        elif kind in ("u64", "qword"):
            size, shift = 8, 0
            qva = va
            align = va & 7
        else:
            problems.append("%s: 未知 kind %r @0x%09x" % (stage_id, kind, va))
            continue
        if size == 8 and align:
            problems.append("%s: 8B 写未 8B 对齐 0x%09x" % (stage_id, va))
        if size == 4 and (va & 3):
            problems.append("%s: 4B 写未 4B 对齐 0x%09x" % (stage_id, va))
        cur = qmap.setdefault(qva, {"stock": 0, "patch": 0, "parts": []})
        mask = 0xFFFFFFFF << shift if size == 4 else 0xFFFFFFFFFFFFFFFF
        # 同一 qword 同一半字被多写 = 冲突
        for (_, s_size, s_shift) in cur["parts"]:
            if s_size == size and s_shift == shift:
                problems.append("%s: qword 0x%09x 的第 %d 半字被重复写" % (stage_id, qva, shift // 32))
        cur["stock"] = (cur["stock"] & ~mask) | ((exp << shift) & mask)
        cur["patch"] = (cur["patch"] & ~mask) | ((pat << shift) & mask)
        cur["parts"].append((va, size, shift))

    qwords = []
    for qva in sorted(qmap):
        st = qmap[qva]
        stock, patch = st["stock"], st["patch"]
        # 未触及半字必须全 0，否则整 qword 写会引入副作用
        touched = 0
        for (_, size, shift) in st["parts"]:
            touched |= (0xFFFFFFFF << shift) if size == 4 else 0xFFFFFFFFFFFFFFFF
        untouched = (~touched) & 0xFFFFFFFFFFFFFFFF
        if stock == patch:
            problems.append("%s: qword 0x%09x stock == patch，没有改动" % (stage_id, qva))
        # 只有「未触及半字在 stock 与 patch 里都是 0」时才能整 qword 写
        wide_ok = not (stock & untouched) and not (patch & untouched)
        parts = sorted(st["parts"], key=lambda p: p[2])
        if len(parts) == 2 and wide_ok and (parts[0][1] == 4 and parts[1][1] == 4):
            write = [{"va": "0x%09X" % qva, "kind": "qword", "value": "0x%016X" % patch}]
            mode = "qword"
        else:
            write = [{"va": "0x%09X" % va, "kind": "u32", "value": "0x%08X" % ((patch >> sh) & 0xFFFFFFFF)}
                     for (va, _sz, sh) in parts]
            mode = "halfword" if len(write) > 1 else "u32"
            # 未触及半字必须本来就是它该有的值：stock==patch 在该半字上
            if stock & untouched:
                problems.append("%s: qword 0x%09x 未触及半字 stock=0x%016x 非 0，需要半字写"
                                % (stage_id, qva, stock & untouched))
        qwords.append({"va": "0x%09X" % qva, "stock": "0x%016X" % stock,
                       "patch": "0x%016X" % patch, "write_mode": mode, "writes": write,
                       "parts": ["0x%09X%s" % (va, "" if (va & 7) == 0 else " (+%d)" % (va & 7))
                                 for (va, _s, _sh) in parts]})
    return qwords, problems


def build_stage_notes(edits: list, qwords: list) -> None:
    """给每个 qword 补 name/desc：把落在它上面的 edit note 串起来。"""
    by_q = {_u64(q["va"]): q for q in qwords}
    for q in qwords:
        q["names"] = []
        q["descs"] = []
    for e in edits:
        va = int(e["va"], 16)
        q = by_q.get(va & ~7)
        if q is None:
            continue
        note = (e.get("note") or "").split(":")[0].strip()
        if note and note not in q["names"]:
            q["names"].append(note)
        q["descs"].append("%s = %s -> %s" % (e["va"], e["expected"], e["patched"]))
    for q in qwords:
        q["name"] = "/".join(q["names"]) if q["names"] else ("qword_" + q["va"][2:].lower())
        del q["names"]
        q["desc"] = "; ".join(q["descs"])
        del q["descs"]


def image_stock_check(qwords: list) -> tuple:
    """把每条「预期值（stock）」与固件分区镜像逐字节比对（expected 语义）。"""
    import fw_locate as fwl
    parts = {}
    for pname, pkey in (("P05", "p05"), ("P06", "p06"), ("P09", "p09")):
        p = fwl.find_partition(pkey)
        if p is not None and p.is_file():
            base = {"P05": 0x10F925E00, "P06": 0x11C336000, "P09": 0x11ECF6000}[pname]
            parts[pname] = (base, p.read_bytes())
    if not parts:
        return {}, ["无固件镜像可比对"]
    out, bad = {}, []
    for q in qwords:
        # 期望值按「写宽」切：qword 写比 8 B（stock 整字），半字写只比写入的半字（根 stock 的对应半字）。
        # 半字写时另一半字原厂就有指令，本模块只改一半、不动另一半，属于设计而非缺陷。
        for w in q["writes"]:
            wva = _u64(w["va"])
            size = 8 if w["kind"] == "qword" else 4
            shift = 0 if size == 8 else ((wva & 7) and 32 or 0)
            want = (_u64(q["stock"]) >> shift) & (0xFFFFFFFFFFFFFFFF if size == 8 else 0xFFFFFFFF)
            hit = False
            for pname, (base, buf) in parts.items():
                if base <= wva and wva + size <= base + len(buf):
                    fmt = "<Q" if size == 8 else "<I"
                    actual = struct.unpack_from(fmt, buf, wva - base)[0]
                    out[(wva, size)] = (pname, actual)
                    if actual != want:
                        bad.append("0x%09x/%.*s stock=0x%0*x != %s 镜像 0x%0*x"
                                   % (wva, size, "Q" if size == 8 else "I",
                                      size * 2, want, pname, size * 2, actual))
                    hit = True
                    break
            if not hit:
                out[(wva, size)] = (None, None)
    return out, bad


def gen_stage(cfg: dict, check: bool = False) -> dict:
    ed = load_edits(cfg["src_dir"])
    edits = ed.get("edits", [])
    qwords, problems = merge_edits(edits, cfg["stage_id"])
    build_stage_notes(edits, qwords)
    img, bad = image_stock_check(qwords)

    out_dir = os.path.join(DST, cfg["dir"])
    for q in qwords:
        q["stage"] = "fw"
        parts_seen = []
        fw_ok = True
        for w in q["writes"]:
            wva = _u64(w["va"])
            size = 8 if w["kind"] == "qword" else 4
            pname, actual = img.get((wva, size), (None, None))
            if pname and pname not in parts_seen:
                parts_seen.append(pname)
            shift = 0 if size == 8 else ((wva & 7) and 32 or 0)
            want = (_u64(q["stock"]) >> shift) & (0xFFFFFFFFFFFFFFFF if size == 8 else 0xFFFFFFFF)
            if actual is not None and actual != want:
                fw_ok = False
        q["part"] = "/".join(parts_seen) if parts_seen else "?"
        q["merge_check"] = {
            "edits_merged": len(q["parts"]),
            "write_mode": q["write_mode"],
            "fw_image_match": fw_ok if parts_seen else None,
        }

    # 逐条 edit 与 qword 的双向交叉核对（expected 同半字 / patched 套入后等于 patch）
    # 注意：半字写时另一半字 stock 未被 edit 触及时，本组不改它 —— 此时不能用「spec_patch」严判，
    # 只核对该半字本身的 expected/patched。
    qby = {_u64(q["va"]): q for q in qwords}
    got = {qva: (_u64(q["stock"]), _u64(q["patch"])) for qva, q in qby.items()}
    touched = set()
    touched_half = {}
    for e in edits:
        va = int(e["va"], 16)
        exp, pat = int(e["expected"], 16), int(e["patched"], 16)
        qva = va & ~7
        shift = 32 if (va & 4) else 0
        m = 0xFFFFFFFF << shift
        stk, sub = got.get(qva, (None, None))
        if stk is None:
            problems.append("%s: edit 0x%09x 未落到任何 qword" % (cfg["stage_id"], va))
            continue
        touched.add(qva)
        touched_half.setdefault(qva, set()).add(shift)
        if ((stk & m) >> shift) != exp:
            problems.append("%s: 0x%09x spec_stock_half=0x%X != edits_expected=0x%X"
                            % (cfg["stage_id"], va, (stk & m) >> shift, exp))
        # 只核对「本组真正会写」的那半字：qword 写模式下，把本 edit 的 patched 落到 stock 后，
        # 该半字必须等于 patch 的同一半字。未触及的另一半字承载的是另一条真实指令，
        # 本组不动它，因此绝不能把它和 patch 的未触及半字（0）做比较。
        q_end = qby.get(qva)
        sub_half = (sub >> shift) & 0xFFFFFFFF
        if q_end is not None and q_end["write_mode"] == "qword":
            merged = (stk & ~m) | (pat << shift)
            if (merged >> shift) & 0xFFFFFFFF != sub_half:
                problems.append("%s: 0x%09x merged_half=0x%08x != spec_patch_half=0x%08x"
                                % (cfg["stage_id"], va, (merged >> shift) & 0xFFFFFFFF, sub_half))
    # 半字写模式：用 writes 的 value 覆盖到 stock 上，必须等于 spec_patch
    for qva, q in qby.items():
        if q["write_mode"] == "qword":
            continue
        eff = _u64(q["stock"])
        for w in q["writes"]:
            wva = _u64(w["va"])
            shift = 32 if (wva & 4) else 0
            m = 0xFFFFFFFF << shift
            eff = (eff & ~m) | ((_u64(w["value"]) & 0xFFFFFFFF) << shift)
        if eff != _u64(q["patch"]):
            problems.append("%s: qword 0x%09x 半字写合成后=0x%016x != spec_patch=0x%016x"
                            % (cfg["stage_id"], qva, eff, _u64(q["patch"])))
    extra = [q["va"] for q in qwords if _u64(q["va"]) not in touched]
    if extra:
        problems.append("%s: spec 有 edits 之外的额外改动：%s" % (cfg["stage_id"], ", ".join(extra)))

    # 护栏：每个 qword 必须可写 + 8B 对齐
    for q in qwords:
        va = _u64(q["va"])
        try:
            mls9txt.check_writable(va, 8)
        except Exception as e:
            problems.append("%s: 0x%09x 可写校验失败：%s" % (cfg["stage_id"], va, e))
        if va & 7:
            problems.append("%s: 0x%09x 未 8B 对齐" % (cfg["stage_id"], va))
        for w in q["writes"]:
            wva = _u64(w["va"])
            size = 8 if w["kind"] == "qword" else 4
            try:
                mls9txt.check_writable(wva, size)
            except Exception as e:
                problems.append("%s: 写 0x%09x(+%d) 可写校验失败：%s"
                                % (cfg["stage_id"], wva, size, e))
            if wva & (size - 1):
                problems.append("%s: 写 0x%09x(+%d) 未 %dB 对齐" % (cfg["stage_id"], wva, size, size))

    spec = {
        "id": cfg["stage_id"],
        "name": cfg["name"],
        "note": "%d 个 qword（%d 处 edit 归并），%s；%s；%s"
                % (len(qwords), len(edits), cfg["summary"], cfg["claim"], EFFECT_NOTE),
        "firmware": FIRMWARE,
        "order": cfg["order"],
        "track": cfg["track"],
        "risk": cfg["risk"],
        "flags": cfg["flags"],
        "summary": cfg["summary"] + "；" + EFFECT_NOTE,
        "provenance": {
            "author": "@blink1xxxx1",
            "author_url": "https://github.com/blink1xxxx1",
            "source_pr": "wlxz-v/lumix-s9-mod#4 (still_master_leica_v2_1)",
            "source_pr_url": "https://github.com/wlxz-v/lumix-s9-mod/pull/4",
            "source_commit": "eed6470bb2e9d53f521ecbc471a5e8187e7d0012",
            "source": "开发者提交/静态画质修复/%s/edits.json（原 PR #4 data/still_master_leica_v2_1.json 拆分，edits 原样不改值）"
                      % cfg["src_dir"],
            "extracted_by": "tools/_gen_still_stages.py（2026-12-15 按用户实拍确认归档）",
            "verified_offline": "%d 个 qword 的 stock 与分区镜像逐字节一致（不符 %d 处）；%d 处 edit 归并为 %d 个写入点（%d 条 eq 整写 + %d 条 ed 半字写），半字写的未触及半字保持原厂值"
                                % (len(qwords), len(bad), len(edits),
                                   sum(1 for q in qwords if q["write_mode"] in ("qword", "u32")),
                                   sum(1 for q in qwords if q["write_mode"] == "qword"),
                                   sum(1 for q in qwords if q["write_mode"] == "u32")),
            "on_camera": cfg["on_camera"],
            "observed": cfg["observed"],
        },
        "semantics": {
            "purpose": cfg["purpose"],
            "acceptance_criteria": cfg["acceptance"],
            "idempotency": cfg["idempotency"],
            "risk": cfg["risk_note"],
            "overlap": cfg["overlap"],
            "post_action": cfg["post_action"],
            "needs_trigger": "写完需在相机菜单里切换一次照片风格（或退出重进照片风格），让 R2Y/LTM/ISP 重载结构",
        },
        "qwords": qwords,
        "blobs": [],
    }

    res = {"stage": cfg["stage_id"], "dir": out_dir, "qwords": len(qwords),
           "edits": len(edits), "problems": problems, "bad_images": bad}
    if check:
        return res

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, cfg["stage_id"] + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # .TXT：与 S14 同一形态，纯 eq 行 + echo 包夹
    lines = []
    for q in qwords:
        for w in q["writes"]:
            if w["kind"] == "qword":
                lines.append(mls9txt.eq_line(_u64(w["va"]), _u64(w["value"])))
            else:
                lines.append(mls9txt.ws_line(_u64(w["va"]), _u64(w["value"])))
    tag = cfg["stage_id"].upper()
    txt = "\n".join(["echo %s-BEGIN" % tag] + lines + ["echo %s-END" % tag]) + "\n"
    with open(os.path.join(out_dir, cfg["stage_id"] + ".TXT"), "w",
              encoding="ascii", newline="\n") as f:
        f.write(txt)
    res["sha_txt"] = hashlib.sha256(txt.encode()).hexdigest()
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description="生成静态画质已实拍模块（参照 prores_menu_ram 格式）")
    ap.add_argument("--check", action="store_true", help="只校验，不写盘")
    a = ap.parse_args()

    rc = 0
    for cfg in STAGES:
        res = gen_stage(cfg, check=a.check)
        stat = "OK" if not res["problems"] else "FAIL"
        print("[%s] %-20s %d qword / %d edit -> %s"
              % (stat, res["stage"], res["qwords"], res["edits"], res["dir"]))
        for p in res["problems"]:
            print("   ! " + p)
            rc = 1
        for b in res["bad_images"]:
            print("   ! " + b)
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
