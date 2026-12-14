# S12_3kog_100p —— Track E · 3K Open Gate 2880×1920 @ 100.00p（旗舰）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：75 个 qword（scratch=4, FW=71）+ 0 个 blob（0 B）
- **来源**：`tools/mlmode_s9.py (MODES['3kog_100p'], --no-lv)`

## 实拍验证依据

- **真机实拍**：2026-12-08 真机 PASS：P1057894.MOV = HEVC 2880x1920 @100p yuv420p10le 40.7 Mbps (1056 帧 / 10.56s), CLAHE-SIFT k=1.0000 (405内点), 0/99 重帧, 正圆
- **离线校验**：全量 eq 行与 mls9txt.build_mode('3kog_100p') 逐条一致，stock 值与 P06/P09 镜像逐字节一致

## 语义与上机要点

- **menu**：关闭 E-防抖；必须 PAL；MOV · FHD 100.00p (0x00FB) 10-bit HEVC 4:2:0 150M，切走再切回一次
- **chroma_sampling**：只能选 10-bit HEVC 4:2:0（选 4:2:2 会导致取景冻死/按录即锁）
- **live_view_flag**：--no-lv（只改录制管线，跳过 0x11CC5FA70 LV 热写以防 USB-CDC 掉线）
- **trigger**：武装后必须在机内菜单切走再切回该画质一次，迫使 LUT/crop/DESC 重算

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py apply --dry-run
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py export-txt --out S12_3kog_100p.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py status  --port COM3
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py apply   --port COM3
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py verify  --port COM3
python -X utf8 已过实拍/S12_3kog_100p/s12_3kog_100p.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `s12_3kog_100p.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `s12_3kog_100p.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
