# prores_bank7_4k —— P09 Preset4 Bank-7 环缓冲补丁（4K ProRes & 低速卡大缓冲录制）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：1 个 qword（scratch=0, FW=1）+ 0 个 blob（0 B）
- **来源**：`tools/mlprores.py (PRORES4K_QADDR) / tools/mlunlock_s9.py (prores_bank7_4k) / prores_menu_ram`

## 实拍验证依据

- **真机实拍**：2026-12-05 mlprores 实拍（UHD 4K 25p 553M / C4K 25p 541M & 811M）及 2026-12-07 S0b 实拍（P1057845/P1057846 4096x2160 ProRes 818.0 Mbps）全程验证 PASS
- **离线校验**：1 个 P09 qword（0x11F0ED7F8）与分区 09 镜像（分区09_启动后3副本_postboot3_r.bin）逐字节一致，+4 处 csel -> nop

## 语义与上机要点

- **purpose**：单点开启 P09 Preset4 Bank-7 内存布局（1,036 MB Bank-7 ring + 254 MB 0xC0），适用于 4K/C4K ProRes 与低速 SD 卡录制缓冲抗溢出
- **target_insn**：0x11F0ED7FC (+4): csel w1, w1, w0, eq (0x1A800021) -> nop (0xD503201F)
- **idempotency**：与 prores_menu_ram 的 prores_bank7_4k 同址同值，可独立使用也可与 prores_menu_ram 幂等叠加
- **chroma_sampling**：与采样无关（仅改内存环分配逻辑）

> [!NOTE]
> 本模块仅包含 `0x11F0ED7F8` 这 **1 条 qword**（`prores_menu_ram` 中已包含同址同值补丁）。单独归档以便在仅需 Bank-7 大环缓冲（如低速卡录制场景）时直接作为独立卡模块注入；与 `prores_menu_ram` 叠加完全幂等。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py apply --dry-run
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py export-txt --out prores_bank7_4k.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py status  --port COM3
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py apply   --port COM3
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py verify  --port COM3
python -X utf8 已过实拍/prores_bank7_4k/prores_bank7_4k.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `prores_bank7_4k.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `prores_bank7_4k.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
