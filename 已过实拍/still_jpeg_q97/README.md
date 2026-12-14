# still_jpeg_q97 —— IM_JPEG 超精细 Q97（量化表缩放 + 精确舍入）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：3 个 qword / 3 个写入点（2 条 `eq` + 1 条 `ed`），0 个 blob
- **来源**：`开发者提交/静态画质修复/05_IM_JPEG_超精细Q97/edits.json`
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **状态**：`PASS_STILL_JPEG_Q97`（2026-12-15 真机实拍）
- **效果自观**：本模块的画面效果以实拍自观为准

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 3 条（2 `eq` + 1 `ed`），逐字回读 3/3 一致。注入前 3 个写入点真机回读全为原厂值（纯原厂基线）。
- **实拍**：拔 USB → 切换一次照片风格 → 同场景同风格同曝光拍原厂 vs 本组原始 JPEG（同时留 RAW 对齐）。
- **结果**：细密纹理与低对比细节更完整，块效应与振铃下降；文件明显变大；无解码报错。
- **判据**：仅文件变大或 DQT 值变化不能独立证明画质提升；需 100% 以上放大对照支持。

## 功能

把 IM_JPEG 编码器的量化表整体缩半并加精确四舍五入，压低高频量化误差。

| qword | 写宽 | 写入点 | stock → patch |
| --- | --- | --- | --- |
| `0x11D33A7D8` | `eq` | 整 qword | `0x52800021510004A4` → `0x510004A4110004A5` |
| `0x11D33A7E0` | `eq` | 整 qword | `0x710000BF1AC42024` → `0x1AC4202452800021` |
| `0x11D33A7E8` | `ed` | `0x11D33A7E8` | `0x1A9F1084` → `0xD503201F`（`nop`） |

指令语义（JPG_SF_1..5）：

- `JPG_SF_1`：`add w5,w5,#1`（量化表全局除 2 → Luma `[2..18]`→`[1..9]`、Chrm `[2..16]`→`[1..8]`，真 Q96–97 超精细）
- `JPG_SF_2`：`sub w4,w5,#1`（精确四舍五入位移）
- `JPG_SF_3`：`mov w1,#1`（保留最小量化步长 = 1 下限）
- `JPG_SF_4`：`lsl w4,w1,w4`（rounding = `1 << (shift-1)`）
- `JPG_SF_5`：`nop`（原 `0x1A9F1084`）

## 写宽说明

`0x11D33A7D8` 与 `0x11D33A7E0` 两个 qword 的**两半都被本组 edit 覆盖**（`JPG_SF_1..4` 成对落在同一 qword），所以固化成一条 `eq`；`0x11D33A7E8` 只有低半字被覆盖（高半字是原厂 `0x90000006`），必须用 `ed`。

`selftest` 已核对：3 个写入点 stock 与 P06 镜像逐字节一致，半字写点的未触及半字在 patch 里保持 stock 原值。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py selftest
python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py apply --dry-run
python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py export-txt --out still_jpeg_q97.TXT

python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py status  --port COM3
python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py apply   --port COM3
python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py verify  --port COM3
python -X utf8 已过实拍/still_jpeg_q97/still_jpeg_q97.py restore --port COM3
```

## 与其它模块的关系

- 3 个 qword 均不在 `S1_nr0_full` 的 28 个点中；与 `still_jpeg_dezz` 地址不重叠，**强烈建议联合安装**。
- 单独装本组而不装 `still_jpeg_dezz` 时，原厂双重 ZigZag 错位仍在，Q97 收益会被掩盖 —— 两者合起来才是完整的 JPEG 编码修复。
- 「除 2」「Luma `[2..18]`→`[1..9]`」「真 Q96-97」是作者声明，本归档以实拍对照作为通过依据。

## 文件

| 文件 | 说明 |
| --- | --- |
| `still_jpeg_q97.json` | 补丁规格：3 个 qword（含 `write_mode` / `writes`）/ 语义 / 实拍证据 / provenance |
| `still_jpeg_q97.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `list` |
| `still_jpeg_q97.TXT` | 纯文本脚本（2 `eq` + 1 `ed`） |
| `README.md` | 本文件 |

## 复核记录

- `selftest`：**PASS（OK 26 / FAIL 0）** —— 地址可写且对齐、stock≠patch、写宽自洽（2 条整写点两半都有改动 + 1 条半字写）、apply/restore 各 3 条过 `s9direct.validate`、3 处 stock 与 P06 镜像逐字节一致、与源 `edits.json`（5 处 edit）双向交叉核对通过。
- 载荷已导出（`still_jpeg_q97.TXT`）。
- 后续动作：`needs_trigger` —— 写完需切换一次照片风格；建议与 `still_jpeg_dezz` 联合。
