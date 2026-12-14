# 静态画质修复 · 分项归档（still_master_leica_v2_1）

来源：PR #4（wlxz-v/lumix-s9-mod，head `eed6470`，作者 blink1xxxx1）的 `data/still_master_leica_v2_1.json`。原始全量包 138 edits → 81 qword，按原 note 前缀/符号语义拆成 6 个可独立测试的分项。每条 edit 的 `va`/`kind`/`expected`/`patched`/`note` 原样复制，未改补丁值；原包完整留档在 `00_全量原版/`。

## 证据状态（2026-12-15，先读）

**六组全部已通过真机实拍（2026-12-15）。** 主仓 `data/verified_modes_manifest.json` **v1.6.0** 的 `verified_pass_stages` 为 20 条：15 条视频/菜单/既有 + 5 条本次升格的静态模块；另有 `S14_raw14bit_photo`（=`02_真14-bit_RAW` 升格，改走 sensor mode 数据表路径，状态 `PASS_SENSOR_PATH_14BIT`）。本归档的 6 组与前次状态的对照：

| 组 | 补丁语义/作者宣称 | 2026-12-15 实拍结论 | 归档模块 |
|---|---|---|---|
| 01 HighEdge-Only | 关多路 NR/LPF/Low·MedEdge，只留 HighEdge | **PASS**：白描边/暗晕消失、锐度保留、无花屏。8 条全与 S1 同址同值（S1 full 在场时已 patched，restore 会撤掉 S1 的 8 点）。 | `已过实拍/still_sharp_heo/` |
| 02 称真 14-bit RAW | 改 still 驱动/位深表与返回 | **PASS_SENSOR_PATH_14BIT**：RW2 tag10=14、过曝 peak=16383、暗部无补零空洞。 | `已过实拍/S14_raw14bit_photo/` |
| 03 LTM 微反差 | 写 LTM_YSBPOF/YSBNOF | **PASS**：微反差/立体感提升、无 banding、高光未过冲。1.25×/1.06× 系数仍是作者解释。 | `已过实拍/still_ltm_micro/` |
| 04 关闭 ChromaSupp | 原题“高 ISO 暗部色彩恢复” | **PASS**：高 ISO 暗部彩色层次回来、无明显色斑。设备语义仍是关闭两项 ChromaSupp；与 photo_safe 同址同值。 | `已过实拍/still_chroma_rec/` |
| 05 IM_JPEG | 作者称 Q97/超精细量化 | **PASS**：细密纹理更完整、块效应/振铃下降。建议与 06 联合安装。 | `已过实拍/still_jpeg_q97/` |
| 06 zigzag | 作者称双重 ZigZag 量化表修复 | **PASS**：块对称改善、色度伪影下降、无解码报错。109 u32 → 58 qword。 | `已过实拍/still_jpeg_dezz/` |

**共同写宽语义**：01/03/04/05/06 的源数据是 32 位半字 edit。单半字 qword 必须用 `ed` 只写那半字（另一半承载原厂真实指令），两半都覆盖的 qword 才固化 `eq`；见各归档模块 README 的「写宽说明」。02 的 4 个 qword 未触及半字本身就是目标值，可整写。

**共同后续动作**：写完拔 USB → 切换一次照片风格（如 Standard → V-Lite → Standard），强制 R2Y/LTM/ISP 重载。

完整证据、地址差异见 [`../项目实拍对照.md`](../项目实拍对照.md) / [`../项目实拍证据.json`](../项目实拍证据.json)。组内 `edits.json`、`edits.csv` 和原包仍是原始补丁数据（未改）。

## 分项索引

| 编号 | 目录（兼容原名） | 界面显示标题 | edits | qword | VA 范围 |
|---|---|---|---:|---:|---|
| 01 | `01_HighEdgeOnly_零白边微锐/` | HighEdge-Only 零白边微锐（实拍 PASS → still_sharp_heo） | 8 | 8 | 0x11D3D9F18 – 0x11D3DFF74 |
| 02 | `02_真14-bit_RAW/` | 真 14-bit RAW（实拍 PASS → S14_raw14bit_photo；目录名沿用） | 4 | 4 | 0x11CC29604 – 0x11E3D0E2C |
| 03 | `03_LTM_硬件3D微反差/` | LTM 硬件 3D 微反差（实拍 PASS → still_ltm_micro） | 10 | 6 | 0x11D3AB6E4 – 0x11D3AB7F4 |
| 04 | `04_高ISO暗部色彩恢复/` | 关闭 ChromaSupp（实拍 PASS → still_chroma_rec） | 2 | 2 | 0x11D3DC4BC – 0x11D3DC6C8 |
| 05 | `05_IM_JPEG_超精细Q97/` | IM_JPEG 量化/舍入改动（实拍 PASS → still_jpeg_q97） | 5 | 3 | 0x11D33A7D8 – 0x11D33A7E8 |
| 06 | `06_双重ZigZag量化表修复/` | 双重 ZigZag 量化表修复（实拍 PASS → still_jpeg_dezz） | 109 | 58 | 0x11E5771E4 – 0x11E5773C8 |
| 合计 | | **独立静态 PASS：6** | 138 | 81 | |

## 目录内容

- `00_全量原版/still_master_leica_v2_1.json` — PR 原样全量包（138 edits）。
- `<分项目录>/edits.json` — 该组的独立补丁包，可交给 `s9_still_patch.py apply/restore` 做单组实测（先满足隔离规则）。
- `<分项目录>/edits.csv` — 同组逐条 edit 的表格（index,va,kind,expected,patched,note）。
- `<分项目录>/README.md` — 作者功能说明/条目清单/用法，以及顶部补充的**项目证据状态与拟做验收判据**。
- `分项索引.json` — 机器可读六组索引与统计，新增 `display_title`、`verification_status`、`evidence_ref`、`evidence_summary` 等。
- `归档自检.json` — 拆分自检、离线检查与证据标注状态。
- `bt_flash/s9_still_patch.py` — PR 原件副本；`mlconsole.py` 是它需要的依赖（放在上一级，保持 PR 的相对 import）。

## 拆分自检（结构性事实，不等于功效/安全验证）

- 138 条 edit 全部归入且只归入一组；6 组合计 138 edits / 81 qword（112 u32 + 26 arm64，全在 P06），与全量一致。
- 原包同一 qword 内没有跨组 edit；拆分后 6 组之间 0 个 qword 重叠。可逐组试验，但**每次从统一基线单独 apply，不能与 S1/photo_safe 混装**。
- qword 数：01=8、02=4、03=6（10 edits）、04=2、05=3（5 edits）、06=58（109 edits）。
- 与 `tools/mlnr0_v2.py` S1 当前 28 个点比对：10 条同址同值（4 条名称字面相同，6 条 PR 名称多 `_OFF` 后缀）。01 的 8 条全部在其中：3 条在 photo_safe，5 条不在；04 的 2 条都在 S1 full 与 photo_safe。不是地址冲突，也不是本归档的实拍 PASS。
- 原 PR 正文写“81 个 P05/P06/P09 qword”，实际这 138 条全在 P06。

## 隔离与用法（仓库根目录）

**先恢复一个可追溯的统一基线。** 若先前装过 `S1_nr0_full`/`photo_safe`，先使用所属工具 `tools/mlnr0_v2.py restore ...` 回原厂，或按项目既有规程完整断电回原厂 RAM 态。随后 `status` 确认这 81 qword 全部 stock，再从下面三行开始一次只测一组。

```bash
# 仅在确认是统一原厂 RAM 基线后做只读预检；期望 stock=81 patched=0 other=0
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status --port COM4 开发者提交/静态画质修复/00_全量原版/still_master_leica_v2_1.json
# 以下一次只运行一个分项：status → apply（核对回读）→ 拍照/对照 → restore
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py status  --port COM4 开发者提交/静态画质修复/<组>/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py apply   --port COM4 开发者提交/静态画质修复/<组>/edits.json
python -X utf8 开发者提交/静态画质修复/bt_flash/s9_still_patch.py restore --port COM4 开发者提交/静态画质修复/<组>/edits.json
```

`status` 只 preflight 读；`apply` 把 expected 写到 patched 并回读；`restore` 把 patched 写回 expected。**脚本不记录是谁装的**：若 S1 full 在场，PR 01 的 8 点已经 patched，`apply` 不写新值，`restore` 会撤掉 S1 的 8 点；photo_safe 在场时 01 的 3 点、04 的 2 点重叠也会被 restore 撤掉，产生混合态。故 `patched>0` 不能证明本归档曾经独立生效，详见 [`../项目实拍对照.md`](../项目实拍对照.md) 第 5 节。`apply` 后按 `post_action` 拔 USB、切换一次照片风格重载 R2Y/LTM；只有实际样张按对应判据通过，才在记录里写该组 PASS。

上机准备与记录格式见 [`../上机实测清单.md`](../上机实测清单.md)、[`../上机实测记录模板.csv`](../上机实测记录模板.csv)。蓝牙 hook 的阻塞项仍见 [`../PR4_复核结论.md`](../PR4_复核结论.md)。
