# 05 · IM_JPEG 超精细 Q97

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：5
- 本组 qword：3
- VA 范围：0x11d33a7d8 – 0x11d33a7e8
- kind：arm64 ×5

## 证据状态（2026-12-15）

**已复现并真机实拍 PASS（2026-12-15）。原「未实拍，仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 5 条 arm64 edit 归并为 3 个 qword（`0x11D33A7D8/7E0/7E8`，写宽 2 `eq` + 1 `ed`）在**纯原厂基线**注入后逐字回读 3/3 一致。拔 USB → 切一次照片风格 → 同场景同风格同曝光拍原厂 vs 本组原始 JPEG（同时留 RAW 对齐）：**细密纹理与低对比细节更完整，块效应与振铃下降，文件明显变大，无解码报错**，判 **`PASS_STILL_JPEG_Q97`**。
>
> 判据：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
>
> 归档模块：[`../../已过实拍/still_jpeg_q97/`](../../已过实拍/still_jpeg_q97/)（JSON 规格 + 独立 `.py` 工具 + README + `still_jpeg_q97.TXT`）。
>
> 主仓 manifest `verified_pass_stages` 已收录 `still_jpeg_q97`，状态 **`PASS_STILL_JPEG_Q97`**。
>
> **历史记录（已作废的旧判断）**：本组 5 条 arm64 改 3 个 qword（JPG_SF_1..5），不在 S1 的 28 点中，项目无本组静态 PASS，也无本归档独立测得的 PNG/JPEG 编码质量。原 note 的“除 2”“Luma [2..18]→[1..9] 等”“真 Q96–Q97 超精细”均是作者声明；量化步长改动未必等于实际输出主观质量提升。

> **写宽提醒**：本组源数据是 32 位半字 edit，单半字 qword 必须用 `ed` 只写那半字，两半都覆盖的 qword 才固化 `eq`，见归档模块 README 的「写宽说明」。

## 上机验收（判据 + 2026-12-15 实测结果）

统一原厂基线→只装本组→回读确认 3 个 qword patched；同场景、同照片风格/同 JPEG 质量档和同曝光拍原厂 vs 本组的原始 JPEG（可同时留 RAW 以便对齐），解析实际 DQT 表与文件大小确认量化改动在场，100% 或更高放大对比细密纹理、低对比细节、块效应、振铃、色边和噪声。作者宣称需由 JPEG 实测对照支持；仅写入成功、仅文件变大或仅 DQT 值变化不能独立证明 Q97/画质提升。
## 功能

JPG_SF_1..5 改 JPEG 量化表缩放：Luma [2..18]→[1..9]、Chrm [2..16]→[1..8]、最小步长 1 下限、舍入移位。

建议观察：看 JPG 文件大小、量化表与细节块状伪影。

## 本组条目（`edits.csv` 为完整表）

- `0x11D33A7D8` — JPG_SF_1: add w5,w5,#1 (JPEG量化表全局除2 -> Luma [2..18]->[1..9], Chrm [2..16]->[1..8] 真Q96-97超精细)
- `0x11D33A7DC` — JPG_SF_2: sub w4,w5,#1 (精确四舍五入位移)
- `0x11D33A7E0` — JPG_SF_3: mov w1,#1 (保留最小量化步长=1下限)
- `0x11D33A7E4` — JPG_SF_4: lsl w4,w1,w4 (rounding = 1 << (shift-1))
- `0x11D33A7E8` — JPG_SF_5: nop

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/05_IM_JPEG_超精细Q97/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/05_IM_JPEG_超精细Q97/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/05_IM_JPEG_超精细Q97/edits.json
```

- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“Q96–Q97 超精细与画质收益”均是开发者声明，不是本归档验收结论。
