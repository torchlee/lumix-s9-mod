# still_sharp_heo —— HighEdge-Only 零白边微锐（静态 R2Y 锐化/降噪全关）

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：8 个 qword / 8 个写入点（全 `ed` 半字写），0 个 blob
- **来源**：`开发者提交/静态画质修复/01_HighEdgeOnly_零白边微锐/edits.json`
- **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，`data/still_master_leica_v2_1.json`）
- **状态**：`PASS_STILL_R2Y_HIGHEDGE_ONLY`（2026-12-15 真机实拍）
- **效果自观**：本模块的画面效果以实拍自观为准

## 实拍验证依据（2026-12-15，真机 PASS）

- **注入**：COM3 注入 8 条 `ed`，逐字回读 8/8 一致。注入前 8 个地址真机回读全为原厂值（纯原厂基线，未叠加 `S1_nr0_full` / `photo_safe`）。
- **实拍**：拔 USB → 切换一次照片风格 → 同场景同曝光拍原厂 vs 本组 RAW+JPEG。
- **结果**：硬边白色描边与暗晕消失，锐度保留；平坦区未见异常颗粒、细纹过锐；无花屏、色错、块损。
- **判据**：只有样张对照支持「只留 HighEdge、白边/锐度达预期」才记通过；语义解读不代替功效结论。

## 功能

关闭 YNR / EdgeNR / SkinLPF / LowEdge(MedEdge) Tune+Setup / EdgeDotNoise 共 8 点，只保留 HighEdge 锐化路径。

| 地址 | 原名 | stock → patch | 语义 |
| --- | --- | --- | --- |
| `0x11D3D9F18` | R2Y_YNR_OFF | `0xB92F0003` → `0xB92F001F` | `str w3,[x0,#0x2f00]` → `str wzr,[x0,#0x2f00]` |
| `0x11D3DA060` | R2Y_EdgeNR_OFF | `0x39400023` → `0x52800003` | `ldrb w3,[x1]` → `mov w3,#0` |
| `0x11D3DAACC` | R2Y_MedEdge_Setup_OFF | `0x33000222` → `0x121F7842` | `bfxil w2,w17,#0,#1` → `and w2,w2,#0xfffffffe` |
| `0x11D3DAE54` | R2Y_MedEdge_Tune_OFF | `0x39400026` → `0x52800006` | `ldrb w6,[x1]` → `mov w6,#0` |
| `0x11D3DB2E8` | R2Y_LowEdge_Setup_OFF | `0x33000122` → `0x121F7842` | `bfxil w2,w9,#0,#1` → `and w2,w2,#0xfffffffe` |
| `0x11D3DB680` | R2Y_LowEdge_Tune_OFF | `0x39400025` → `0x52800005` | `ldrb w5,[x1]` → `mov w5,#0` |
| `0x11D3DB9E8` | R2Y_EdgeDotNoise_OFF | `0xB9310003` → `0xB931001F` | `str w3,[x0,#0x3100]` → `str wzr,[x0,#0x3100]` |
| `0x11D3DFF74` | R2Y_SkinLPF_OFF | `0xB9330002` → `0xB933001F` | `str w2,[x0,#0x3300]` → `str wzr,[x0,#0x3300]` |

## 写宽说明（重要）

本组 8 条全部是 **32 位半字写**：每个 8 B qword 只被一条 edit 覆盖，另一半字承载原厂另一条真实指令。因此载荷用 `ed <va> <8hex>`，**绝不能**用 `eq` 整 qword 写 —— 整写会把邻居指令清零。

`selftest` 已逐点核对：8 个写入点的 stock 与 P06 分区镜像逐字节一致（0 处不符），未触及半字在 patch 里保持 stock 原值。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py selftest

# 导出纯文本 eq/ed 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py apply --dry-run
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py export-txt --out still_sharp_heo.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py status  --port COM3
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py apply   --port COM3
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py verify  --port COM3
python -X utf8 已过实拍/still_sharp_heo/still_sharp_heo.py restore --port COM3
```

## 与其它模块的关系

- **与 `S1_nr0_full` 同址同值 8 点**：4 条字面相同（YNR / EdgeNR / SkinLPF / EdgeDotNoise），另 4 条多 `_OFF` 后缀。S1 full 在场时这 8 个 qword 已是 patched：`apply` 预检视为已就绪不写新值，但 `restore` 会把这 8 点一起还原（含 S1 的对应点）。
- **S1 视频 PASS ≠ 本组静态 PASS**，且用户实测 S1 full 拍照静态花屏。本组是在**纯原厂基线**上单独实拍通过的，不得与 S1 full 混装后再声称「只装了本组」。
- 与 ProRes / 视频档无地址重叠。

## 文件

| 文件 | 说明 |
| --- | --- |
| `still_sharp_heo.json` | 补丁规格：8 个 qword（含 `write_mode` / `writes`）/ 语义 / 实拍证据 / provenance |
| `still_sharp_heo.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` / `list` |
| `still_sharp_heo.TXT` | 纯文本 `ed` 脚本（8 条），供 SD 卡 / 串口脚本路径直接喂入 |
| `README.md` | 本文件 |

## 复核记录

- `selftest`：**PASS（OK 53 / FAIL 0）** —— 地址可写且 4B 对齐、stock≠patch、写宽自洽（全半字写、未触及半字保持 stock）、apply/restore 各 8 条过 `s9direct.validate`、8 处 stock 与 P06 镜像逐字节一致、与源 `edits.json` 双向交叉核对通过。
- 载荷已导出 8 条 `ed`（`still_sharp_heo.TXT`）。
- 后续动作：`needs_trigger` —— 写完需在相机菜单里切换一次照片风格，强制 R2Y 重载。
