# still_chroma_rec —— 高 ISO 暗部色彩恢复（关闭 R2Y ChromaSupp）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：2 个 qword / 2 个写入点（全 `ed` 半字写），0 个 blob
- **来源**：`开发者提交/静态画质修复/04_高ISO暗部色彩恢复/edits.json`
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **状态**：`PASS_STILL_CHROMA_RECOVERY`（2026-12-15 真机实拍）
- **效果自观**：本模块的画面效果以实拍自观为准

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 2 条 `ed`，逐字回读 2/2 一致。注入前 2 个地址真机回读全为原厂值（纯原厂基线，未叠加 `S1_nr0_full` / `photo_safe`）。
- **实拍**：拔 USB → 切换一次照片风格 → 固定高 ISO（6400 / 12800）拍含色卡/织物/暗部场景，原厂 vs 本组 RAW+JPEG 对照。
- **结果**：暗部可辨彩色层次回来，未出现明显色斑/色溢成型。
- **判据**：关闭抑制若只是让暗部更花、更噪，不记「恢复」；需原始样张支持收益。

## 功能

停用 R2Y 链的两项色度抑制，让高 ISO 暗部不再被抹成灰块。

| 地址 | 原名 | stock → patch | 语义 |
| --- | --- | --- | --- |
| `0x11D3DC4BC` | R2Y_ChromaSupp_Setup_OFF | `0x33000047` → `0x121F78E7` | `bfxil w7,w2,#0,#1` → `and w7,w7,#0xfffffffe` |
| `0x11D3DC6C8` | R2Y_ChromaSupp_Tune_OFF | `0x33000062` → `0xD503201F` | `bfxil w2,w3,#0,#1` → `nop` |

## 写宽说明

两条都是 **32 位半字写**：`0x11D3DC4B8` 与 `0x11D3DC6C8` 两个 qword 各自只有一个半字被覆盖，另一半字是原厂真实指令（`0x39400022` / `0x33000062`）。因此载荷用 `ed`，不能用 `eq` 整写。

`selftest` 已核对：2 个写入点 stock 与 P06 镜像逐字节一致，未触及半字在 patch 里保持 stock 原值。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py selftest
python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py apply --dry-run
python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py export-txt --out still_chroma_rec.TXT

python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py status  --port COM3
python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py apply   --port COM3
python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py verify  --port COM3
python -X utf8 已过实拍/still_chroma_rec/still_chroma_rec.py restore --port COM3
```

## 与其它模块的关系

- 2 条与 `S1_nr0_full` 的 `photo_safe` 同址同值（字面少 `_OFF` 后缀）：`R2Y_ChromaSupp_Setup` / `R2Y_ChromaSupp_Tune`。与 `photo_safe` 幂等叠加（预检把已是 PATCHED 视为通过）。
- 「高 ISO 暗部色彩恢复」是按原 note / 符号语义的解读；设备代码的直接语义是**关闭两项 ChromaSupp**。功效已由本次实拍确认，但不得把语义解读当作独立证据。
- 与 ProRes / 视频档无地址重叠。

## 文件

| 文件 | 说明 |
| --- | --- |
| `still_chroma_rec.json` | 补丁规格：2 个 qword（含 `write_mode` / `writes`）/ 语义 / 实拍证据 / provenance |
| `still_chroma_rec.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `list` |
| `still_chroma_rec.TXT` | 纯文本 `ed` 脚本（2 条） |
| `README.md` | 本文件 |

## 复核记录

- `selftest`：**PASS（OK 23 / FAIL 0）** —— 地址可写且 4B 对齐、stock≠patch、写宽自洽、apply/restore 各 2 条过 `s9direct.validate`、2 处 stock 与 P06 镜像逐字节一致、与源 `edits.json` 双向交叉核对通过。
- 载荷已导出（`still_chroma_rec.TXT`）。
- 后续动作：`needs_trigger` —— 写完需切换一次照片风格，强制 R2Y 重载。
