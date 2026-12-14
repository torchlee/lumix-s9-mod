# S3_cs4k_25p —— Track C · 4K/C4K CinemaScope 24/25/30p

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：139 个 qword（scratch=10, FW=129）+ 0 个 blob（0 B）
- **来源**：`tools/mlmode_s9.py (MODES['cs4k_25p'], --no-lv)`

## 实拍验证依据

- **真机实拍**：2026-12-07 真机 PASS：P1057856.MOV = HEVC 4096x1728 @25p yuv420p10le 151.8 Mbps (168 帧 / 6.72s, 比例 2.3704:1), 正常起停回放
- **离线校验**：全量 eq 行与 mls9txt.build_mode('cs4k_25p') 逐条一致，stock 值与 P06/P09 镜像逐字节一致

## 语义与上机要点

- **menu**：MOV · 4K/C4K 25p/24p/29.97p 10-bit HEVC 4:2:0（勿选 H.264 4:2:2），切走再切回一次
- **chroma_sampling**：只能选 10-bit HEVC 4:2:0（选 4:2:2 会导致取景冻死/按录即锁）
- **live_view_flag**：--no-lv（只改录制管线，跳过 0x11CC5FA70 LV 热写以防 USB-CDC 掉线）
- **trigger**：武装后必须在机内菜单切走再切回该画质一次，迫使 LUT/crop/DESC 重算

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py apply --dry-run
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py export-txt --out S3_cs4k_25p.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py status  --port COM3
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py apply   --port COM3
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py verify  --port COM3
python -X utf8 已过实拍/S3_cs4k_25p/s3_cs4k_25p.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `s3_cs4k_25p.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `s3_cs4k_25p.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
