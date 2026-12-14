# still_ltm_micro —— LTM 硬件 3D 微反差（YSBPOF 1.25x / YSBNOF 1.06x）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：6 个 qword / 6 个写入点（2 条 `ed` + 4 条 `eq`），0 个 blob
- **来源**：`开发者提交/静态画质修复/03_LTM_硬件3D微反差/edits.json`
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **状态**：`PASS_STILL_LTM_MICRO_CONTRAST`（2026-12-15 真机实拍）
- **效果自观**：本模块的画面效果以实拍自观为准

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 6 条（2 `ed` + 4 `eq`），逐字回读 6/6 一致。注入前 6 个写入点真机回读全为原厂值（纯原厂基线）。
- **实拍**：拔 USB → 切换一次照片风格 → 同曝光同场景拍原厂 vs 本组 RAW+JPEG。
- **结果**：亮部/中间调微反差与立体感提升，渐变未见明显 banding，高光未过冲，暗部噪声未明显变差。
- **判据**：只有对照支持收益且无不可接受副作用才记通过；常量写入本身不算通过。

## 功能

把 LTM 的亮部/暗部微反差系数从原厂常量抬到 320 / 272 并常驻寄存器：

- `LTM_YSBPOF_1..5` → `0x140`（320 = **1.25x**）
- `LTM_YSBNOF_1..5` → `0x110`（272 = **1.06x**，修复原厂砍半的 0.5x）
- 第 5 条 `b 0x11d3ab708` / `b 0x11d3ab808` 直接跳过原写入路径，把 `0x01400140` / `0x01100110` 常驻 P06，不怕开关机

## 地址与写宽

| qword | 写宽 | 写入点 | stock → patch |
| --- | --- | --- | --- |
| `0x11D3AB6E0` | `ed` | `0x11D3AB6E4` | `0xD2800002` → `0xD2802802`（`mov x2,#0x140`） |
| `0x11D3AB6E8` | `eq` | 整 qword | `0xB340206279400023` → `0xF2C02802F2A02802` |
| `0x11D3AB6F0` | `eq` | 整 qword | `0xB370206279400423` → `0x14000005F2E02802` |
| `0x11D3AB7E0` | `ed` | `0x11D3AB7E4` | `0xD2800002` → `0xD2802202`（`mov x2,#0x110`） |
| `0x11D3AB7E8` | `eq` | 整 qword | `0xB340206279400023` → `0xF2C02202F2A02202` |
| `0x11D3AB7F0` | `eq` | 整 qword | `0xB370206279400423` → `0x14000005F2E02202` |

**写宽说明（重要）**：`0x11D3AB6E0` / `0x11D3AB7E0` 这两个 qword 里只有低半字被本组 edit 覆盖，高半字是原厂另一条真实指令（`0x54000288`），因此只能用 `ed` 写低半字；`0x11D3AB6E8` / `0x11D3AB6F0` / `0x11D3AB7E8` / `0x11D3AB7F0` 两个半字都被本组 edit 覆盖（`movk` 链 + 尾跳转拼合），才固化成一条 `eq`。

`selftest` 已逐点核对：6 个写入点 stock 与 P06 镜像逐字节一致（0 处不符），半字写模式下未触及半字在 patch 里保持 stock 原值。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py selftest

# 导出纯文本 eq/ed 脚本
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py apply --dry-run
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py export-txt --out still_ltm_micro.TXT

# 串口直连
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py status  --port COM3
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py apply   --port COM3
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py verify  --port COM3
python -X utf8 已过实拍/still_ltm_micro/still_ltm_micro.py restore --port COM3
```

## 与其它模块的关系

- 6 个 qword 均不在 `S1_nr0_full` 的 28 个点中，也不在 `photo_safe` 里；与 ProRes / 视频档无地址重叠，可叠加。
- 必须从统一原厂基线起装，不得叠加在 `S1_nr0_full` 之上再声称「只装了本组」。
- 1.25× / 1.06× 是作者对常量/安装路径的解释，本归档未独立验证其实际系数。

## 文件

| 文件 | 说明 |
| --- | --- |
| `still_ltm_micro.json` | 补丁规格：6 个 qword（含 `write_mode` / `writes`）/ 语义 / 实拍证据 / provenance |
| `still_ltm_micro.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `list` |
| `still_ltm_micro.TXT` | 纯文本脚本（2 `ed` + 4 `eq`），供 SD 卡 / 串口脚本路径直接喂入 |
| `README.md` | 本文件 |

## 复核记录

- `selftest`：**PASS（OK 39 / FAIL 0）** —— 地址可写且对齐、stock≠patch、写宽自洽（2 条半字写 + 4 条整写，且整写点两半都有改动）、apply/restore 各 6 条过 `s9direct.validate`、6 处 stock 与 P06 镜像逐字节一致、与源 `edits.json`（10 处 edit）双向交叉核对通过。
- 载荷已导出（`still_ltm_micro.TXT`）。
- 后续动作：`needs_trigger` —— 写完需切换一次照片风格，强制 LTM/ISP 重载。
