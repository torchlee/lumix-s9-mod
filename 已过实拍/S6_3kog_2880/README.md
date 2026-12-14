# S6_3kog_2880 —— Track D · 3K Open Gate 2880×1920 @ 48/50/60p

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：105 个 qword（scratch=6, FW=99）+ 0 个 blob（0 B）
- **来源**：`tools/mlmode_s9.py (MODES['3kog_2880'], --no-lv)`

## 实拍验证依据

- **真机实拍**：2026-12-07 真机 PASS：P1057860.MOV = HEVC 2880x1920 @50p yuv420p10le 196.3 Mbps (5.76s, 比例 1.500 = 3:2)
- **离线校验**：全量 eq 行与 mls9txt.build_mode('3kog_2880') 逐条一致，stock 值与 P06/P09 镜像逐字节一致

## 语义与上机要点

- **menu**：MOV · 4K (3840x2160) 50p/59.94p/48p 10-bit HEVC 4:2:0，切走再切回一次
- **chroma_sampling**：只能选 10-bit HEVC 4:2:0（选 4:2:2 会导致取景冻死/按录即锁）
- **live_view_flag**：--no-lv（只改录制管线，跳过 0x11CC5FA70 LV 热写以防 USB-CDC 掉线）
- **trigger**：武装后必须在机内菜单切走再切回该画质一次，迫使 LUT/crop/DESC 重算

> 如需同步开启 3:2 实时取景比例，可再叠加同目录下的 `S6_3kog_2880_lv_3to2` 模块（建议离线/断线重连通道下发）。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py apply --dry-run
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py export-txt --out S6_3kog_2880.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py status  --port COM3
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py apply   --port COM3
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py verify  --port COM3
python -X utf8 已过实拍/S6_3kog_2880/s6_3kog_2880.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `s6_3kog_2880.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `s6_3kog_2880.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
