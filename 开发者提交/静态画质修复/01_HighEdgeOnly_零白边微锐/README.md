# 01 · HighEdge-Only 零白边微锐

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：8
- 本组 qword：8
- VA 范围：0x11d3d9f18 – 0x11d3dff74
- kind：arm64 ×8

## 证据状态（2026-12-15）

**已复现并真机实拍 PASS（2026-12-15）。原「未实拍，仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 8 条（8 个 qword，全 `ed` 半字写）在**纯原厂基线**（未叠加 S1_nr0_full / photo_safe）注入后，注入前 8 点真机回读均为原厂值，注入后逐条回读 8/8 一致。拔 USB → 切换一次照片风格 → 同曝光同场景拍原厂 vs 本组对照：**白描边/暗晕消失、锐度保留、无花屏**，判 **`PASS_STILL_R2Y_HIGHEDGE_ONLY`**。
>
> 判据：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
>
> 归档模块：[`../../已过实拍/still_sharp_heo/`](../../已过实拍/still_sharp_heo/)（JSON 规格 + 独立 `.py` 工具 + README + `still_sharp_heo.TXT`）。
>
> 主仓 manifest `verified_pass_stages` 已收录 `still_sharp_heo`，状态 **`PASS_STILL_R2Y_HIGHEDGE_ONLY`**。
>
> **历史记录（已作废的旧判断）**：本组 8 条全部与主仓 S1（`tools/mlnr0_v2.py`）的 28 个点同址同值：4 条名称字面相同（YNR/EdgeNR/SkinLPF/EdgeDotNoise），另 4 条的 PR 名称多 `_OFF` 后缀。其中 YNR、EdgeNR 属 S1 的 nr2d 组，SkinLPF 属 chroma，共 3 条在 `photo_safe`；低/中边缘 Tune+Setup 与 EdgeDotNoise 共 5 条属 `sharp`，不在 `photo_safe`。`S1_nr0_full` 有视频 A/B PASS，但用户实测该补丁态拍照静态花屏；`photo_safe` 是静态排查假设，18 点仍待真机照片复测。故 S1 的视频 PASS 不是本组静态 PASS，也不能证明本组安全。不得在 S1 full/photo_safe 在场时测本组；S1 full 在场时这 8 个 qword 已是 patched，apply 不写新值、restore 会撤掉 S1 的 8 个点。

> **写宽提醒**：本组源数据是 32 位半字 edit，单半字 qword 必须用 `ed` 只写那半字，两半都覆盖的 qword 才固化 `eq`，见归档模块 README 的「写宽说明」。

## 上机验收（判据 + 2026-12-15 实测结果）

从统一原厂基线只装本组，确认仅这 8 个 qword patched；同场景同曝光拍原厂与本组 RAW+JPEG（100% 或更高放大），重点看硬边白色描边、暗晕、文字/栏杆/枝叶是否改善，同时看平坦区异常颗粒、细纹过锐。只有样张对照支持“只留 HighEdge、白边/锐度达预期”才记通过；出现花屏、色错、块损等记异常失败并恢复。语义解读不代替功效结论。
## 功能

关闭 YNR、EdgeNR、SkinLPF、LowEdge/MedEdge 的 Tune+Setup 与 EdgeDotNoise，只保留 HighEdge 锐化路径。

建议观察：高反差边缘 100% 放大看白边；重点看树叶、栏杆、文字等硬边。

## 本组条目（`edits.csv` 为完整表）

- `0x11D3D9F18` — R2Y_YNR_OFF: str w3,[x0,#0x2f00] -> str wzr,[x0,#0x2f00]
- `0x11D3DA060` — R2Y_EdgeNR_OFF: ldrb w3,[x1] -> mov w3,#0
- `0x11D3DFF74` — R2Y_SkinLPF_OFF: str w2,[x0,#0x3300] -> str wzr,[x0,#0x3300]
- `0x11D3DB680` — R2Y_LowEdge_Tune_OFF: ldrb w5,[x1] -> mov w5,#0
- `0x11D3DB2E8` — R2Y_LowEdge_Setup_OFF: bfxil w2,w9,#0,#1 -> and w2,w2,#0xfffffffe
- `0x11D3DAE54` — R2Y_MedEdge_Tune_OFF: ldrb w6,[x1] -> mov w6,#0
- `0x11D3DAACC` — R2Y_MedEdge_Setup_OFF: bfxil w2,w17,#0,#1 -> and w2,w2,#0xfffffffe
- `0x11D3DB9E8` — R2Y_EdgeDotNoise_OFF: str w3,[x0,#0x3100] -> str wzr,[x0,#0x3100]

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/01_HighEdgeOnly_零白边微锐/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/01_HighEdgeOnly_零白边微锐/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/01_HighEdgeOnly_零白边微锐/edits.json
```

- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“只保留 HighEdge、减少白边/锐度提升”均是开发者声明，不是本归档验收结论。
