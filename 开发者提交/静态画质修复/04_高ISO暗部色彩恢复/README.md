# 04 · 高 ISO 暗部色彩恢复

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：2
- 本组 qword：2
- VA 范围：0x11d3dc4bc – 0x11d3dc6c8
- kind：arm64 ×2

## 证据状态（2026-12-15）

**已复现并真机实拍 PASS（2026-12-15）。原「未实拍，仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 2 条 arm64（2 个 qword，2 条 `ed` 半字写）在**纯原厂基线**注入后逐字回读 2/2 一致。拔 USB → 切一次照片风格 → 高 ISO（6400 / 12800）拍含色卡/织物/暗部场景对照：**暗部可辨彩色层次回来，未出现明显色斑/色溢成型**，判 **`PASS_STILL_CHROMA_RECOVERY`**。
>
> 判据：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
>
> 归档模块：[`../../已过实拍/still_chroma_rec/`](../../已过实拍/still_chroma_rec/)（JSON 规格 + 独立 `.py` 工具 + README + `still_chroma_rec.TXT`）。
>
> 主仓 manifest `verified_pass_stages` 已收录 `still_chroma_rec`，状态 **`PASS_STILL_CHROMA_RECOVERY`**。
>
> **历史记录（已作废的旧判断）**：本组 2 条 arm64（关闭 R2Y_ChromaSupp_Setup、把 R2Y_ChromaSupp_Tune 置 NOP）与 S1 的两个点同址同值：R2Y_ChromaSupp_Setup_OFF / R2Y_ChromaSupp_Tune_OFF；两条名称字面少 `_OFF`。它们都属 S1 的 `photo_safe` 候选，但 photo_safe 仍待拍照验证，S1 full 的视频 PASS 不能移花接木为静态结果。**归组为“高 ISO 暗部色彩恢复”是按原 note/符号语义的推断**：设备代码的直接语义是关闭两项 ChromaSupp；恢复暗部颜色是否成立需上机对照。

> **写宽提醒**：本组源数据是 32 位半字 edit，单半字 qword 必须用 `ed` 只写那半字，两半都覆盖的 qword 才固化 `eq`，见归档模块 README 的「写宽说明」。

## 上机验收（判据 + 2026-12-15 实测结果）

先在统一原厂基线，确认本组 2 个 qword 原先 stock；只装本组并回读。固定高 ISO（例如 6400、12800）拍含彩色色卡/织物/暗部的场景，原厂与本组 RAW+JPEG 对照，记录暗部可辨颜色层次、偏色、彩噪、色溢/色斑与亮度细节。关闭抑制若只是让暗部更花、更噪，不记“恢复”；需原始样张和指标支持收益，且回原厂后能复现对照。若当时 S1/photo_safe 在场，不能声称只装了本组。
## 功能

关闭 R2Y_ChromaSupp_Setup 与 R2Y_ChromaSupp_Tune（2 条）。

建议观察：高 ISO 暗部颜色、暗部彩噪。

## 本组条目（`edits.csv` 为完整表）

- `0x11D3DC4BC` — R2Y_ChromaSupp_Setup_OFF: bfxil w7,w2,#0,#1 -> and w7,w7,#0xfffffffe
- `0x11D3DC6C8` — R2Y_ChromaSupp_Tune_OFF: bfxil w2,w3,#0,#1 -> nop

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/04_高ISO暗部色彩恢复/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/04_高ISO暗部色彩恢复/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/04_高ISO暗部色彩恢复/edits.json
```

- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“暗部色彩恢复”均是开发者声明，不是本归档验收结论。
