# X422_4K_OG_50p —— Track X4 · 4K Open Gate 变形宽银幕 50p (H.264 10-bit 4:2:2)

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：37 个 qword（scratch=6, FW=31）+ 0 个 blob（0 B）
- **来源**：`tools/mlmode_s9_422_exp.py (EXPERIMENTAL_MODES['x422_4k_og_50p'], _set_bps('x422_4k_og_50p'))`

## 实拍验证依据

- **真机实拍**：2026-12-09 真机 PASS：P1057915.MOV = H.264 High 4:2:2 3840x2160 @50.000p yuv422p10le 199.5 Mbps (480 帧 / 9.6s)
- **离线校验**：37 个改动 qword 与 mlmode_s9_422_exp install/status（含 200M 码率覆盖）及 P06/P09 镜像逐字节一致

## 语义与上机要点

- **menu**：MOV · 4K (3840x2160) 50p · H.264 10-bit 4:2:2 · 200M，切走再切回一次
- **chroma_sampling**：H.264 High 4:2:2 (yuv422p10le)
- **geometry**：3:2 全幅 5952x3968 非等比压入 3840x2160（16:9）；取景与回放纵向压扁属预期，后期无损校正：ffmpeg -i IN.MOV -c copy -aspect 3:2 OUT.mov（SAR 27:32 / DAR 3:2）
- **note_37_vs_21**：含 MODE_BPS 200M 码率覆盖共 37 条改动（与 docs/26 实测 status PATCHED 37 / OTHER 0 完全一致）

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py apply --dry-run
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py export-txt --out X422_4K_OG_50p.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py status  --port COM3
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py apply   --port COM3
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py verify  --port COM3
python -X utf8 已过实拍/X422_4K_OG_50p/x422_4k_og_50p.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `x422_4k_og_50p.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `x422_4k_og_50p.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
