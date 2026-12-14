# S1_nr0_full —— Track B · 真 0% NR & 0% 锐化全链路 v2【视频专用】

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：28 个 qword（scratch=0, FW=28）+ 0 个 blob（0 B）
- **来源**：`tools/mlnr0_v2.py --profile full / data/verified_modes_manifest.json`

## 实拍验证依据

- **真机实拍**：2026-12-07 视频受控 A/B PASS：P1057853.MOV(B1) vs P1057854.MOV(T1), scene_rms_diff=3.35, 1056块配对时间域噪声中位 1.276x/p90 1.680x, 梯度锐度 0.914x, Lap p99 0.812x（仅视频路径 PASS）
- **离线校验**：28/28 指令汇编与 P06 镜像逐字节一致

## 语义与上机要点

- **usage_scope**：【视频专用】仅用于视频录制；拍照路径禁用（实测拍照静态花屏）
- **menu**：任意视频画质；武装后务必切换一次 Photo Style（Standard -> V-Log -> Standard）触发 ISP setup+tuning 重载
- **chroma_sampling**：与采样无关（仅改 ISP，不影响编码器）
- **photo_path_status**：PHOTO_CORRUPTION_REPORTED_2026-12-12（视频 PASS，但 28 点全开态拍照花屏；剔除 SPNR0/1 的 18 点 photo_safe 档尚待实拍复测）

> [!CAUTION]
> **【视频专用】禁止在开启本模块时拍摄静态照片**：`S1_nr0_full`（28 点）仅在**视频路径**通过受控 A/B 实拍验证；2026-12-12 真机实测该补丁态**拍照花屏**（`docs/31` 定位高风险点为 `SPNR0/1`，修复档 `photo_safe` 尚待真机拍照复测）。本模块只用于纯视频录制，拍照前请先 `restore` 或断电清 RAM。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py apply --dry-run
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py export-txt --out S1_nr0_full.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py status  --port COM3
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py apply   --port COM3
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py verify  --port COM3
python -X utf8 已过实拍/S1_nr0_full/s1_nr0_full.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `s1_nr0_full.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `s1_nr0_full.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
