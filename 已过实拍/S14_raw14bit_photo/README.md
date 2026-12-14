# S14_raw14bit_photo —— 真 14-bit RAW 静态读出（sensor mode 数据表路径）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：4 个 qword（FW=4）+ 0 个 blob（0 B），共改写 4 处 32-bit edit
- **来源**：`开发者提交/静态画质修复/02_真14-bit_RAW/edits.json`（原 PR #4 `still_master_leica_v2_1.json` 拆分，edits 原样不改值）
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **原状态**：`FAIL_NO_EFFECT_ON_SENSOR_PATH`（v1 / v2b / v3 三轮实测 12-bit）→ **现已改为 `PASS_SENSOR_PATH_14BIT`**

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 4 个 qword，逐字回读 4/4 一致。注入前 4 个地址真机回读全为原厂值（纯原厂基线，未叠加 `S1_nr0_full` / `photo_safe`）。
- **实拍**：拔 USB → 切换一次照片风格 → 拍 4 张 RAW+JPEG（过曝 A/B、正常 A/B）。

| 文件 | 类型 | 大小 | IFD0 tag10 | rawpy 峰值 | >4095 像素 | >8191 像素 | 满量程像素 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `P1057974.RW2` | 过曝 A | 28,810,240 B | **14** | **16383** | 1,234,768 | 259,110 | 149,768 |
| `P1057975.RW2` | 过曝 B | 28,868,608 B | **14** | **16383** | 1,091,331 | 192,495 | 149,518 |
| `P1057976.RW2` | 正常 A | 29,510,144 B | **14** | 5,416 | 3,088 | 0 | 1 |
| `P1057977.RW2` | 正常 B | 29,495,808 B | **14** | 6,185 | 7,826 | 0 | 1 |

- 四张一致：`black_level_per_channel=[512,512,512,512]`、`white_level=16319`、`raw_pattern` RGBG、`shape=(4016,6016)`。
- 文件尺寸较原厂 12-bit RW2 增加约 **+22~31%**，符合 14-bit packed（1.75 B/px vs 1.5 B/px）。
- **反高位补零**：暗部 5 分位起 200 级窗口的直方图 0 计数格 = 0（P1057974 band 553..753 每格约 85k；P1057976 band 535..735 每格约 150k），即存在连续奇数/间隔 1 的相邻值，排除 `12bit << 2` 的固定偶数间隔。
- 无花屏、黑帧、重启。

## 为什么 v1/v2b/v3 失败而本组成功（根因）

旧三轮改的都是**代码决策门**：

| 轮次 | 补丁点 | 结果 |
| --- | --- | --- |
| v1 | `0x11C83A5B8` / `0x11C83A8B8` 枚举字段 movz 2→3 | 12-bit |
| v2b | 7 点（硬编码 0xC→0xE ×3 + nibble 分支 + v1 两点） | 12-bit |
| v3 | `0x11C84E24C` `and w1,w1,#0xf` → `movz w1,#4` | 12-bit |

本组改的是 **sensor mode 数据表项属性** 加 **最终输出位深请求**：

- `still_drv_table[1]`：`drv=1 → 0`（切 14-bit IMX410 驱动）
- `still_bit_table[1]` / `still_bit_table[3]`：`0x0C → 0x0E`
- `GetStillFinalOutputRawBitSize`：`movz w1,#0xC → #0xE`

结论：**位深由 sensor mode 表项决定，代码门只是请求值/元数据值**（与 `docs/36` 末尾推断一致）。只改代码门 = 元数据链与读出链分叉，RW2 仍是 12-bit。

## 语义与上机要点

- **purpose**：让静止像真正以 14-bit 从 IMX410 读出并写入 RW2（原厂仅 12-bit），提升高光余量与后期拉伸宽容度。
- **acceptance**：`tag10=14` 且过曝组峰值进入 `16383` 量级且 `>4095` 像素数 >0 且暗部直方图无空洞（排除补零）且尺寸 +20% 以上；出现花屏/黑帧/超时判 `FAIL_SENSOR_READOUT_LIMIT`。
- **idempotency**：四点都不在 `S1_nr0_full` 的 28 站点内，与 `prores_menu_ram` / `S2..S12` 视频档无地址重叠，可叠加。但 `photo_safe` 尚未与本组联合实拍。
- **risk**：14-bit 静止读出使 ESR 读出时间接近翻倍（S9 无机械快门），极端场景可能读出超时或果冻加剧；先拍静物/风景验证，再上高速运动。
- **post_action**：拔 USB 后必须**切换一次照片风格**（如 Standard → V-Lite → Standard）强制 R2Y/LTM 与 ISP 位深决策重载，否则旧位深结构仍在缓存里。
- **画质说明**：位深提升 ≠ 画质自动提升。收益在高光余量、暗部拉伸和后期宽容度；文件 +22~31%，写入变慢。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / P06 固件镜像 stock 比对 / edits.json 交叉核对）
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py apply --dry-run
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py export-txt --out S14_raw14bit_photo.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py status  --port COM3
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py apply   --port COM3
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py verify  --port COM3
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py restore --port COM3

# 实拍后按判据裁定 RW2（内置 rawpy 判定，含补零检测）
python -X utf8 已过实拍/S14_raw14bit_photo/S14_raw14bit_photo.py judge "H:/DCIM/105_PANA/P10579[78]*.RW2"
```

`judge` 输出逐张 `tag10 / peak / >4095 / >8191 / dark_zero_cells` 与 `PASS` / `NORMAL-EXPOSURE` / `FAIL`，最后给总体结论。没有任何一张过曝帧时返回 `2`（无法裁定，必须补拍）。

> [!NOTE]
> `judge` 只做**数据判据**。数据 PASS 之后仍需肉眼看 RW2/JPEG 是否花屏、分块、果冻异常——那属于 `FAIL_SENSOR_READOUT_LIMIT` 一栏，工具判不出来。

## 注意：edits.json 的地址语义

`edits.json`（及 `edits.csv`）里的 `0x11E3D0E24` / `0x11E3D0E2C` 是 **8 B qword 内的 +4 字节偏移地址**，不是 8B 对齐的写地址。本模块把它们折算成真实 qword 写：

| edits 地址 | 实际 qword 写地址 | 半字 |
| --- | --- | --- |
| `0x11E3D0E14` | `0x11E3D0E10` | hi32 |
| `0x11E3D0E24` | `0x11E3D0E20` | hi32 |
| `0x11E3D0E2C` | `0x11E3D0E28` | hi32 |
| `0x11CC29604` | `0x11CC29600` | hi32 |

四个 qword 各自的 lo32 已是目标值（`still_drv_table[0]=0`、`still_bit_table[0]=0x0E`、`still_bit_table[2]=0x0E`、`movz w0,#0x8`），因此整 qword 写不引入副作用。`selftest` 已交叉核对这条折算关系（4 处 edit → 4 个 qword，expected 与 spec stock 同半字一致，patched 套入后等于 spec patch）。

## 文件

| 文件 | 说明 |
| --- | --- |
| `S14_raw14bit_photo.json` | 补丁规格：qwords / blobs / 语义 / 实拍证据 / provenance |
| `S14_raw14bit_photo.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `judge` |
| `README.md` | 本文件 |
