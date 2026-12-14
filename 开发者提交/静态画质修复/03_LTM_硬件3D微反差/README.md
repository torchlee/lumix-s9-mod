# 03 · LTM 硬件 3D 微反差

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：10
- 本组 qword：6
- VA 范围：0x11d3ab6e4 – 0x11d3ab7f4
- kind：arm64 ×10

## 证据状态（2026-12-15）

**已复现并真机实拍 PASS（2026-12-15）。原「未实拍，仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 10 条 arm64 edit 归并为 6 个 qword（`0x11D3AB6E0/6E8/6F0/7E0/7E8/7F0`，写宽 2 `ed` + 4 `eq`）在**纯原厂基线**注入后逐字回读 6/6 一致。拔 USB → 切一次照片风格 → 同曝光同场景拍原厂 vs 本组 RAW+JPEG 对照：**亮部/中间调微反差与立体感提升，渐变未见明显 banding，高光未过冲，暗部噪声未明显变差**，判 **`PASS_STILL_LTM_MICRO_CONTRAST`**。
>
> 判据：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
>
> 归档模块：[`../../已过实拍/still_ltm_micro/`](../../已过实拍/still_ltm_micro/)（JSON 规格 + 独立 `.py` 工具 + README + `still_ltm_micro.TXT`）。
>
> 主仓 manifest `verified_pass_stages` 已收录 `still_ltm_micro`，状态 **`PASS_STILL_LTM_MICRO_CONTRAST`**。
>
> **历史记录（已作废的旧判断）**：本组 10 条 arm64 改 6 个 qword（LTM_YSBPOF_1..5、LTM_YSBNOF_1..5），不在 S1 的 28 个点和 photo_safe 中，也未进入项目任何已验收静态补丁。1.25×/1.06× 是作者对常量/安装路径的解释，本归档未独立验证其实际系数、可见收益或拍照副作用；常量命中不等于已实拍 PASS。

> **写宽提醒**：本组源数据是 32 位半字 edit，单半字 qword 必须用 `ed` 只写那半字，两半都覆盖的 qword 才固化 `eq`，见归档模块 README 的「写宽说明」。

## 上机验收（判据 + 2026-12-15 实测结果）

从统一原厂基线只装本组，回读确认 6 个 qword（10 条 arm64 edit）patched；同曝光同场景拍原厂 vs 本组 RAW+JPEG，在亮部微反差、中间调层次、暗部细节与渐变 banding 上做盲评/指标；同时查高光过冲、边缘光晕、暗部噪声是否变差。只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。
## 功能

LTM_YSBPOF_1..5 → 0x140（320=1.25x），LTM_YSBNOF_1..5 → 0x110（272=1.06x，修复原厂砍半 0.5x）。

建议观察：看高光/阴影局部微反差，确认无异常过冲。

## 本组条目（`edits.csv` 为完整表）

- `0x11D3AB6E4` — LTM_YSBPOF_1: mov x2,#0x140 (320=1.25x)
- `0x11D3AB6E8` — LTM_YSBPOF_2: movk x2,#0x140,lsl #16
- `0x11D3AB6EC` — LTM_YSBPOF_3: movk x2,#0x140,lsl #32
- `0x11D3AB6F0` — LTM_YSBPOF_4: movk x2,#0x140,lsl #48
- `0x11D3AB6F4` — LTM_YSBPOF_5: b 0x11d3ab708 (直接写入YSBPOF0/1=0x01400140，常驻P06不怕开关机)
- `0x11D3AB7E4` — LTM_YSBNOF_1: mov x2,#0x110 (272=1.06x 修复原厂砍半0.5x)
- `0x11D3AB7E8` — LTM_YSBNOF_2: movk x2,#0x110,lsl #16
- `0x11D3AB7EC` — LTM_YSBNOF_3: movk x2,#0x110,lsl #32
- `0x11D3AB7F0` — LTM_YSBNOF_4: movk x2,#0x110,lsl #48
- `0x11D3AB7F4` — LTM_YSBNOF_5: b 0x11d3ab808 (直接写入YSBNOF0/1=0x01100110，常驻P06不怕开关机)

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/03_LTM_硬件3D微反差/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/03_LTM_硬件3D微反差/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/03_LTM_硬件3D微反差/edits.json
```

- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“LTM 微反差提升/原厂砍半修复”均是开发者声明，不是本归档验收结论。
