# 02 · 真 14-bit RAW

- 来源：PR #4 `data/still_master_leica_v2_1.json` 的拆分（原样保留该组 edits，不改值）
- 本组 edits：4
- 本组 qword：4
- VA 范围：0x11cc29604 – 0x11e3d0e2c
- kind：u32 ×3、arm64 ×1

## 证据状态（2026-12-14）

**已复现并真机实拍 PASS（2026-12-15）。原「仅作者声明」状态作废，保留为历史记录。**

> 复现结论：本组 4 条（3 u32 + 1 arm64，实际落 4 个 8B qword）在纯原厂基线注入后，真机实拍 `P1057974-77.RW2` 判 PASS —— IFD0 tag10=14、过曝组 rawpy peak=16383、`>4095` 像素 1,234,768 / 1,091,331、白电平 16319、暗部直方图无 0 计数格（排除 12bit<<2 补零）。主仓 S14 由 `FAIL_NO_EFFECT_ON_SENSOR_PATH` 改判 **`PASS_SENSOR_PATH_14BIT`**。
>
> 归档模块：[`../../已过实拍/S14_raw14bit_photo/`](../../已过实拍/S14_raw14bit_photo/)（含 `judge` 判据工具、JSON 规格、TXT）。
>
> 原 v1/v2b/v3 三轮失败的原因是它们改的是**代码决策门**（`0x11C83A5B8`/`0x11C83A8B8`、`0x11C84E24C`），而本组改的是 **sensor mode 数据表项属性**（`still_drv_table` / `still_bit_table`）+ 最终输出位深请求，所以位深真的进了读出链。这与 `docs/36 §7` 的结论一致。
>
> **历史记录（已作废的旧判断）**：此前项目状态为「本组 4 条不在 S1 的 28 点中、无本组真机 PASS」，且引用主仓 S14 v1/v2b/v3（测试点 `0x11C83A5B8`/`0x11C83A8B8`、`0x11C84E24C`）实测 rawpy max=4095、IFD0 tag10=12-bit 作为旁证。那三轮改的是**不同地址的代码决策门**，与本组的数据表路径无关，因此既不能当作本组失败的证据，本组成功后也不代表那三轮的地址有意义。

## 上机验收（判据 + 2026-12-15 实测结果）

原厂 vs 只装本组的同场景高光/过曝多张 RW2。成功宣称至少要有**原始像素数据**达到 14-bit：rawpy 解码大量像素 >4095，过曝组峰值进入约 16383 量级，IFD0 BitsPerSample(tag10)=14；同时核对 tag14/15/16（白平衡/线性黑电平有关字段按格式解释，仅记录）、直方图、文件大小与高光过渡。只改 metadata 而像素全 ≤4095 可能是高位补零/未实际读出，不算 PASS；文件只剩 12-bit 或仍 tag10=12、全是 12-bit 记未达宣称；花屏、黑帧、重启/超时记异常失败并恢复。位数并不自动等于画质提升，完整证据仍要保留原厂对照。

**2026-12-15 实测结果：判据全部命中 → PASS。** 直接用内置工具复判任意一批 RW2：

```bash
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py judge "H:/DCIM/*_PANA/P1*.RW2"
```

输出逐张 `tag10 / peak / >4095 / >8191 / dark_zero_cells`，自动识别「补零假 14-bit」与「未削顶不计入裁定」两种情况。

## 功能

still_drv_table[1] 切到 14-bit IMX410 驱动；still_bit_table[1]/[3] 12→14 bit；GetStillFinalOutputRawBitSize 的 mov w1,#0xc → 0xe。

建议观察：确认 RW2 输出位深/文件大小和高光过渡。

## 本组条目（`edits.csv` 为完整表）

- `0x11E3D0E14` — still_drv_table[1] (Elec): drv=1 -> drv=0 (14-bit IMX410)
- `0x11E3D0E24` — still_bit_table[1] (Elec): 12-bit -> 14-bit
- `0x11E3D0E2C` — still_bit_table[3] (Elec-Alt): 12-bit -> 14-bit
- `0x11CC29604` — GetStillFinalOutputRawBitSize: mov w1,#0xc -> mov w1,#0xe (14-bit RW2)

## 用法（仓库根目录）

```bash
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/02_真14-bit_RAW/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/02_真14-bit_RAW/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/02_真14-bit_RAW/edits.json
```

- **地址语义提醒**：`edits.json` / `edits.csv` 里的 `0x11E3D0E24` / `0x11E3D0E2C` 是 **8B qword 内的 +4 字节偏移**，不是 8B 对齐写地址。真实 qword 写为 `0x11E3D0E20` / `0x11E3D0E28`（各为 hi32）；`0x11E3D0E14` → qword `0x11E3D0E10`，`0x11CC29604` → qword `0x11CC29600`。四个 qword 的 lo32 已是目标值，整 qword 写不引入副作用。
- `status` 只做 preflight 读；`apply` 把本组 expected 改为 patched；`restore` 改回 expected。
- - 本组 qword 与其他组不重叠，但**必须从统一原厂基线且只装本组**；qword 不重叠不等于功效已验，也不等于能叠在 S1/photo_safe 上。`apply`/`restore` 不识别安装者，restore 只把等于本组 patched 的值改回 expected，可能撤掉其他来源的同值补丁。先读 [`../README.md`](../README.md) 与 [`../../项目实拍对照.md`](../../项目实拍对照.md)。
- `00_全量原版/still_master_leica_v2_1.json` 是原 138 条整包，不是逐组验证后的合装包。
- `edits.json`/`edits.csv` 保留作者原始补丁值；本 README 的“证据状态/上机验收”是本归档在 2026-12-14 补充的项目证据与拟测判据。本组无独立静态实拍 PASS，原 note 的“真 14-bit RAW”均是开发者声明，不是本归档验收结论。
