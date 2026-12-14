# still_jpeg_dezz —— 双重 ZigZag 量化表修复（JPEG Chrm/Luma DeZZ）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：58 个 qword / 58 个写入点（51 条 `eq` + 7 条 `ed`），0 个 blob
- **来源**：`开发者提交/静态画质修复/06_双重ZigZag量化表修复/edits.json`
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **状态**：`PASS_STILL_JPEG_DEZZ`（2026-12-15 真机实拍）
- **效果自观**：本模块的画面效果以实拍自观为准

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 58 条（51 `eq` + 7 `ed`），逐字回读 58/58 一致。注入前 58 个写入点真机回读全为原厂值（纯原厂基线）。
- **实拍**：拔 USB → 切换一次照片风格 → 拍原厂 vs 本组同场景同档照片，覆盖细密彩色/黑白周期纹样、文字、自然高频纹理与平滑渐变。
- **结果**：水平/垂直块对称改善，色度块伪影下降；无错色/错位、无解码报错、无坏块。
- **判据**：正常保存不算通过；需 100% 放大做量化对照支持改善。

## 功能

修正 IM_JPEG 量化表的下标映射，消除「索引被 ZigZag 两次」导致的错位：

- `JPEG_Chrm_DeZZ` 58 条（索引 3..59，跳过已对齐项）
- `JPEG_Luma_DeZZ` 51 条（索引 0..60）
- VA 范围：`0x11E5771E4` – `0x11E5773C8`

## 写宽说明（本模块最需要注意的地方）

109 处 `u32` edit 归并成 **58 个 qword / 58 个写入点**：

- **51 个 qword 两半都被覆盖**（相邻两个 DeZZ 索引成对落在同一 qword），固化成一条 `eq` 整写；
- **7 个 qword 只有一半被覆盖**（`0x11E5771E0` / `0x11E5771F8` / `0x11E577200` / `0x11E577208` 等），另一半是原厂真实表项，必须用 `ed` 半字写。

**绝不能**用 109 条 `ed` 逐条半字写来复现本表 —— 那样虽然结果相同但会在串口上多花一倍时间且更易中断；也**绝不能**把 7 个单半字 qword 强行 `eq` 整写，那会清掉相邻表项。本模块的 `writes` 字段就是这两者的精确落盘形态。

`selftest` 已核对：58 个写入点 stock 与 P06 镜像逐字节一致（0 处不符），半字写点的未触及半字在 patch 里保持 stock 原值。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py selftest
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py apply --dry-run
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py export-txt --out still_jpeg_dezz.TXT

python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py status  --port COM3
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py apply   --port COM3
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py verify  --port COM3
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py restore --port COM3
```

耗时提示：58 条写，按 151 ms/条约 **9 秒**。

## 与其它模块的关系

- 与 `S1_nr0_full` / `photo_safe` 无重叠；与 `still_jpeg_q97` 地址不重叠。
- **推荐与 `still_jpeg_q97` 联合安装**：DeZZ 修索引映射，Q97 压量化步长，两者合起来才是完整的 JPEG 编码修复。单独装 DeZZ 时 Q97 收益缺失；单独装 Q97 时错位仍在。
- 与 ProRes / 视频档无地址重叠。

## 文件

| 文件 | 说明 |
| --- | --- |
| `still_jpeg_dezz.json` | 补丁规格：58 个 qword（含 `write_mode` / `writes`）/ 语义 / 实拍证据 / provenance |
| `still_jpeg_dezz.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `list` |
| `still_jpeg_dezz.TXT` | 纯文本脚本（51 `eq` + 7 `ed`） |
| `README.md` | 本文件 |

## 复核记录

- `selftest`：**PASS（OK 252 / FAIL 0）** —— 地址可写且对齐、stock≠patch、写宽自洽（51 条整写点两半都有改动 + 7 条半字写）、apply/restore 各 58 条过 `s9direct.validate`、58 处 stock 与 P06 镜像逐字节一致、与源 `edits.json`（109 处 edit）按 qword 双向交叉核对通过（edits 套入结果 == writes 套入结果）。
- 载荷已导出（`still_jpeg_dezz.TXT`）。
- 后续动作：`needs_trigger` —— 写完需切换一次照片风格；建议与 `still_jpeg_q97` 联合。
