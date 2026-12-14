# 06 · 双重 ZigZag 量化表修复

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：109
- 本组 qword：58
- VA 范围：0x11e5771e4 – 0x11e5773c8
- kind：u32 ×109

## 证据状态（2026-12-15）

**已复现并真机实拍 PASS（2026-12-15）。原「未实拍，仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 109 条 u32 edit 归并为 58 个 qword（51 条 `eq` 整写 + 7 条 `ed` 半字写）在**纯原厂基线**注入后逐字回读 58/58 一致。拔 USB → 切一次照片风格 → 同场景同档拍原厂 vs 本组，覆盖细密彩色/黑白周期纹样、文字、自然高频纹理与平滑渐变：**水平/垂直块对称改善，色度块伪影下降，无错色/错位、无解码报错、无坏块**，判 **`PASS_STILL_JPEG_DEZZ`**。
>
> 判据：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
>
> 归档模块：[`../../已过实拍/still_jpeg_dezz/`](../../已过实拍/still_jpeg_dezz/)（JSON 规格 + 独立 `.py` 工具 + README + `still_jpeg_dezz.TXT`）。
>
> 主仓 manifest `verified_pass_stages` 已收录 `still_jpeg_dezz`，状态 **`PASS_STILL_JPEG_DEZZ`**。
>
> **历史记录（已作废的旧判断）**：本组 109 条 u32 edit 改 58 个 qword（JPEG_Chrm_DeZZ 58 条 + JPEG_Luma_DeZZ 51 条），不在 S1 的 28 点中，也无项目真机验收。原 note 的“修复原厂双重 ZigZag 错位、水平/垂直对称”是作者解释，不是本归档验证的结论；写入 109 个量化表/索引项不代表 JPEG 编码正确或画质已改善。

> **写宽提醒**：本组源数据是 32 位半字 edit，单半字 qword 必须用 `ed` 只写那半字，两半都覆盖的 qword 才固化 `eq`，见归档模块 README 的「写宽说明」。

## 上机验收（判据 + 2026-12-15 实测结果）

统一原厂基线→只装本组→回读确认 58 qword patched；先确认 JPEG/RAW 可正常保存、解码无报错；拍原厂 vs 本组同场景同档照片，包含细密彩色/黑白周期纹样、文字、自然高频纹理与平滑渐变，100% 放大并做量化对照：亮度/色度块伪影、错色/错位、对角和水平/垂直保真是否改善，是否引入新块纹或振铃。正常保存并非功效通过；异常乱码、明显错色、坏块或异常退出记失败并恢复。
## 功能

JPEG_Chrm_DeZZ 58 条 + JPEG_Luma_DeZZ 51 条，修复原厂双重 ZigZag 错位、水平/垂直对称。

建议观察：看 JPEG 水平/垂直块对称性和色度伪影。

## 本组条目（`edits.csv` 为完整表）

- `0x11E5771E4` — JPEG_Chrm_DeZZ[3]: 2->4 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5771E8` — JPEG_Chrm_DeZZ[4]: 2->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5771EC` — JPEG_Chrm_DeZZ[5]: 2->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5771F0` — JPEG_Chrm_DeZZ[6]: 4->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5771F4` — JPEG_Chrm_DeZZ[7]: 2->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5771FC` — JPEG_Chrm_DeZZ[9]: 4->2 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577200` — JPEG_Chrm_DeZZ[10]: 9->2 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577208` — JPEG_Chrm_DeZZ[12]: 5->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577210` — JPEG_Chrm_DeZZ[14]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577214` — JPEG_Chrm_DeZZ[15]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577218` — JPEG_Chrm_DeZZ[16]: 9->2 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57721C` — JPEG_Chrm_DeZZ[17]: 9->2 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577220` — JPEG_Chrm_DeZZ[18]: 9->5 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577224` — JPEG_Chrm_DeZZ[19]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577228` — JPEG_Chrm_DeZZ[20]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57722C` — JPEG_Chrm_DeZZ[21]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577230` — JPEG_Chrm_DeZZ[22]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577234` — JPEG_Chrm_DeZZ[23]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577238` — JPEG_Chrm_DeZZ[24]: 9->4 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57723C` — JPEG_Chrm_DeZZ[25]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577240` — JPEG_Chrm_DeZZ[26]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577244` — JPEG_Chrm_DeZZ[27]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577248` — JPEG_Chrm_DeZZ[28]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57724C` — JPEG_Chrm_DeZZ[29]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577250` — JPEG_Chrm_DeZZ[30]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577254` — JPEG_Chrm_DeZZ[31]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577258` — JPEG_Chrm_DeZZ[32]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57725C` — JPEG_Chrm_DeZZ[33]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577260` — JPEG_Chrm_DeZZ[34]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577264` — JPEG_Chrm_DeZZ[35]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577268` — JPEG_Chrm_DeZZ[36]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57726C` — JPEG_Chrm_DeZZ[37]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577270` — JPEG_Chrm_DeZZ[38]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577274` — JPEG_Chrm_DeZZ[39]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577278` — JPEG_Chrm_DeZZ[40]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57727C` — JPEG_Chrm_DeZZ[41]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577280` — JPEG_Chrm_DeZZ[42]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577284` — JPEG_Chrm_DeZZ[43]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577288` — JPEG_Chrm_DeZZ[44]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57728C` — JPEG_Chrm_DeZZ[45]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577290` — JPEG_Chrm_DeZZ[46]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577294` — JPEG_Chrm_DeZZ[47]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E577298` — JPEG_Chrm_DeZZ[48]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E57729C` — JPEG_Chrm_DeZZ[49]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772A0` — JPEG_Chrm_DeZZ[50]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772A4` — JPEG_Chrm_DeZZ[51]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772A8` — JPEG_Chrm_DeZZ[52]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772AC` — JPEG_Chrm_DeZZ[53]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772B0` — JPEG_Chrm_DeZZ[54]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772B4` — JPEG_Chrm_DeZZ[55]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772B8` — JPEG_Chrm_DeZZ[56]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772BC` — JPEG_Chrm_DeZZ[57]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772C0` — JPEG_Chrm_DeZZ[58]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772C4` — JPEG_Chrm_DeZZ[59]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772C8` — JPEG_Chrm_DeZZ[60]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772CC` — JPEG_Chrm_DeZZ[61]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772D0` — JPEG_Chrm_DeZZ[62]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772D4` — JPEG_Chrm_DeZZ[63]: 9->6 (修复双重ZigZag错位+Studio对称色度)
- `0x11E5772E8` — JPEG_Luma_DeZZ[4]: 1->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5772EC` — JPEG_Luma_DeZZ[5]: 1->3 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5772F0` — JPEG_Luma_DeZZ[6]: 1->4 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5772F4` — JPEG_Luma_DeZZ[7]: 1->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577300` — JPEG_Luma_DeZZ[10]: 2->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577304` — JPEG_Luma_DeZZ[11]: 1->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577308` — JPEG_Luma_DeZZ[12]: 1->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57730C` — JPEG_Luma_DeZZ[13]: 2->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577310` — JPEG_Luma_DeZZ[14]: 2->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577314` — JPEG_Luma_DeZZ[15]: 3->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577318` — JPEG_Luma_DeZZ[16]: 2->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57731C` — JPEG_Luma_DeZZ[17]: 2->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577320` — JPEG_Luma_DeZZ[18]: 2->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577328` — JPEG_Luma_DeZZ[20]: 2->3 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57732C` — JPEG_Luma_DeZZ[21]: 4->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577330` — JPEG_Luma_DeZZ[22]: 3->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577334` — JPEG_Luma_DeZZ[23]: 3->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577338` — JPEG_Luma_DeZZ[24]: 2->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57733C` — JPEG_Luma_DeZZ[25]: 3->1 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577340` — JPEG_Luma_DeZZ[26]: 5->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577344` — JPEG_Luma_DeZZ[27]: 4->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577348` — JPEG_Luma_DeZZ[28]: 5->4 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57734C` — JPEG_Luma_DeZZ[29]: 5->7 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577350` — JPEG_Luma_DeZZ[30]: 5->7 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577354` — JPEG_Luma_DeZZ[31]: 4->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577358` — JPEG_Luma_DeZZ[32]: 5->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57735C` — JPEG_Luma_DeZZ[33]: 5->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577360` — JPEG_Luma_DeZZ[34]: 6->3 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577364` — JPEG_Luma_DeZZ[35]: 6->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577368` — JPEG_Luma_DeZZ[36]: 8->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57736C` — JPEG_Luma_DeZZ[37]: 7->9 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577370` — JPEG_Luma_DeZZ[38]: 6->9 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577374` — JPEG_Luma_DeZZ[39]: 6->7 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577378` — JPEG_Luma_DeZZ[40]: 7->2 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57737C` — JPEG_Luma_DeZZ[41]: 6->3 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577380` — JPEG_Luma_DeZZ[42]: 6->5 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577384` — JPEG_Luma_DeZZ[43]: 5->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577390` — JPEG_Luma_DeZZ[46]: 7->10 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577394` — JPEG_Luma_DeZZ[47]: 7->8 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E577398` — JPEG_Luma_DeZZ[48]: 8->4 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E57739C` — JPEG_Luma_DeZZ[49]: 8->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773A0` — JPEG_Luma_DeZZ[50]: 9->7 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773A4` — JPEG_Luma_DeZZ[51]: 9->7 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773AC` — JPEG_Luma_DeZZ[53]: 5->10 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773B0` — JPEG_Luma_DeZZ[54]: 7->10 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773B4` — JPEG_Luma_DeZZ[55]: 10->9 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773B8` — JPEG_Luma_DeZZ[56]: 10->6 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773BC` — JPEG_Luma_DeZZ[57]: 10->8 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773C0` — JPEG_Luma_DeZZ[58]: 9->8 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773C4` — JPEG_Luma_DeZZ[59]: 10->8 (修复双重ZigZag错位，水平/垂直对称)
- `0x11E5773C8` — JPEG_Luma_DeZZ[60]: 8->10 (修复双重ZigZag错位，水平/垂直对称)

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/06_双重ZigZag量化表修复/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/06_双重ZigZag量化表修复/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/06_双重ZigZag量化表修复/edits.json
```

- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“修复 ZigZag 错位/对称性改善”均是开发者声明，不是本归档验收结论。
