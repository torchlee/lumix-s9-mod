# 已过实拍模块归档（DC-S9 MC8259 / FW 0210）

本目录收录 `D:/DSH/work/lumix-s9-mod` 中**全部已通过真机实拍验证**的独立模块，格式统一参照 `prores_menu_ram/`（JSON 规格 + `.bin` 原始载荷 + 独立 `.py` 工具 + `README.md`），为后续卡模块制作与组合打包做准备。

## 模块总表（24 个独立目录：2 既有/菜单 + 15 视频 + 6 静态 + 1 蓝牙闪光灯）

| 目录 | 归属 | 能力概要 | qword / blob | 实拍证据 |
| --- | --- | --- | ---: | --- |
| [`prores_menu_ram/`](prores_menu_ram/) | BSE / Track A | ProRes 菜单追加（保留 MP4 Lite）+ 43 档 All-Intra 一同解锁（已整合原 `mlprores_hook` / `S0b` 能力） | 17 qword + 2320 B | BSE 台账实机确认（MP4 Lite 与 ProRes 并存 / All-I 43 档） |
| [`prores_bank7_4k/`](prores_bank7_4k/) | P09 / Bank-7 | P09 Preset4 Bank-7 环缓冲补丁（4K ProRes & 低速卡大缓冲录制） | 1 qword + 0 B | 见 `prores_bank7_4k/README.md` |
| [`S1_nr0_full/`](S1_nr0_full/) | Track B | 真 0% NR & 0% 锐化全链路 v2【视频专用】 | 28 qword + 0 B | 见 `S1_nr0_full/README.md` |
| [`S2_cs6k_25p/`](S2_cs6k_25p/) | Track C | 6K CinemaScope 5952×2512 @ 24/25/30p | 27 qword + 0 B | 见 `S2_cs6k_25p/README.md` |
| [`S3_cs4k_25p/`](S3_cs4k_25p/) | Track C | 4K/C4K CinemaScope 24/25/30p | 139 qword + 0 B | 见 `S3_cs4k_25p/README.md` |
| [`S4_cs4k_240/`](S4_cs4k_240/) | Track C | 4K/C4K CinemaScope 48/50/60p | 147 qword + 0 B | 见 `S4_cs4k_240/README.md` |
| [`S5_cs4k_83/`](S5_cs4k_83/) | Track C | 4K/C4K XPan 满宽 8:3 @ 48/50/60p | 147 qword + 0 B | 见 `S5_cs4k_83/README.md` |
| [`S6_3kog_2880/`](S6_3kog_2880/) | Track D | 3K Open Gate 2880×1920 @ 48/50/60p | 105 qword + 0 B | 见 `S6_3kog_2880/README.md` |
| [`S7_3kog_2976/`](S7_3kog_2976/) | Track D | 3K Open Gate 2976×1984 @ 48/50/60p（核心） | 105 qword + 0 B | 见 `S7_3kog_2976/README.md` |
| [`S8_2kog_120p/`](S8_2kog_120p/) | Track E | 2K Open Gate 1920×1280 @ 100/119.88p | 60 qword + 0 B | 见 `S8_2kog_120p/README.md` |
| [`S9_3k_cs_120p/`](S9_3k_cs_120p/) | Track E | 3K CinemaScope 2880×1152 @ 100/119.88p | 69 qword + 0 B | 见 `S9_3k_cs_120p/README.md` |
| [`S10_3k_us_120p/`](S10_3k_us_120p/) | Track E | 3K UltraScope 2880×960 @ 100/119.88p | 69 qword + 0 B | 见 `S10_3k_us_120p/README.md` |
| [`S12_3kog_100p/`](S12_3kog_100p/) | Track E | 3K Open Gate 2880×1920 @ 100.00p（旗舰） | 75 qword + 0 B | 见 `S12_3kog_100p/README.md` |
| [`3k169_120p/`](3k169_120p/) | Track E/HFR | 3K 16:9 2880×1600 @ 119.88p | 74 qword + 0 B | 见 `3k169_120p/README.md` |
| [`S6_3kog_2880_lv_3to2/`](S6_3kog_2880_lv_3to2/) | Track D-LV | 3K Open Gate 实时取景 3:2 比例补丁层 | 22 qword + 0 B | 见 `S6_3kog_2880_lv_3to2/README.md` |
| [`X422_4K_OG_50p/`](X422_4K_OG_50p/) | Track X4 | 4K Open Gate 变形宽银幕 50p (H.264 10-bit 4:2:2) | 37 qword + 0 B | 见 `X422_4K_OG_50p/README.md` |
| [`X422_4K_5994p/`](X422_4K_5994p/) | Track X4 | 4K Open Gate 变形宽银幕 59.94p (H.264 10-bit 4:2:2) | 37 qword + 0 B | 见 `X422_4K_5994p/README.md` |
| [`S14_raw14bit_photo/`](S14_raw14bit_photo/) | Track S / 静态 | 真 14-bit RAW 静态读出（sensor mode 数据表路径） | 4 qword + 0 B | `P1057974-77.RW2`（tag10=14 / peak 16383 / 暗部无补零空洞） |
| [`still_sharp_heo/`](still_sharp_heo/) | Track S / 静态 | HighEdge-Only 零白边微锐（YNR/EdgeNR/SkinLPF/LowEdge/MedEdge/EdgeDotNoise 全关，只留 HighEdge）；效果自观 | 8 qword + 0 B | 2026-12-15 真机实拍：白描边/暗晕消失、锐度保留、无花屏 |
| [`still_ltm_micro/`](still_ltm_micro/) | Track S / 静态 | LTM 硬件 3D 微反差（YSBPOF 1.25x / YSBNOF 1.06x 常驻 P06）；效果自观 | 6 qword + 0 B | 2026-12-15 真机实拍：微反差/立体感提升、无 banding、高光未过冲 |
| [`still_chroma_rec/`](still_chroma_rec/) | Track S / 静态 | 高 ISO 暗部色彩恢复（关闭 R2Y ChromaSupp Setup/Tune）；效果自观 | 2 qword + 0 B | 2026-12-15 真机实拍：暗部彩色层次恢复、无明显色斑 |
| [`still_jpeg_q97/`](still_jpeg_q97/) | Track S / 静态 | IM_JPEG 超精细 Q97（量化表缩半 + 精确舍入 + 步长 1 下限）；效果自观 | 3 qword + 0 B | 2026-12-15 真机实拍：细密纹理更完整、块效应/振铃下降 |
| [`still_jpeg_dezz/`](still_jpeg_dezz/) | Track S / 静态 | 双重 ZigZag 量化表修复（JPEG Chrm 58 + Luma 51 条索引重映射）；效果自观 | 58 qword + 0 B | 2026-12-15 真机实拍：块对称改善、色度伪影下降、无解码报错 |
| [`bt_flash/`](bt_flash/) | Track BT-Flash / 蓝牙闪光灯 | 机身直连外置 BLE LED 灯的零延迟快门同步：ADI 自动 TTL 快门钩（距离 + 曝光）/ 56 B 固定功率同步钩 / 机身 bt 进程 968 B BLE GATT 客户端热补丁；**效果自观** | 2 个 32 位入口字（三选一钩子）+ 4 blob + 1 payload | 提交作者 @blink1xxxx1 称已完成实拍（本仓无独立证据文件，依据作者声明）；**效果自观** |

## 作者标注

本目录 24 个归档目录按作者分两类：

- **@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）——**其余 17 个既有归档目录**：[`prores_menu_ram/`](prores_menu_ram/)、[`prores_bank7_4k/`](prores_bank7_4k/)、[`S1_nr0_full/`](S1_nr0_full/)、[`S2_cs6k_25p/`](S2_cs6k_25p/)、[`S3_cs4k_25p/`](S3_cs4k_25p/)、[`S4_cs4k_240/`](S4_cs4k_240/)、[`S5_cs4k_83/`](S5_cs4k_83/)、[`S6_3kog_2880/`](S6_3kog_2880/)、[`S7_3kog_2976/`](S7_3kog_2976/)、[`S8_2kog_120p/`](S8_2kog_120p/)、[`S9_3k_cs_120p/`](S9_3k_cs_120p/)、[`S10_3k_us_120p/`](S10_3k_us_120p/)、[`S12_3kog_100p/`](S12_3kog_100p/)、[`3k169_120p/`](3k169_120p/)、[`S6_3kog_2880_lv_3to2/`](S6_3kog_2880_lv_3to2/)、[`X422_4K_OG_50p/`](X422_4K_OG_50p/)、[`X422_4K_5994p/`](X422_4K_5994p/)。每个目录的 `README.md` 末尾有「## 作者标注」一节，其 JSON 的 `provenance.author` 为 `"@Roadless"`（`prores_menu_ram/` 的 `prores_add.json` 与 `alli_add.json` 两个都带），`data/verified_modes_manifest.json` 中对应条目带 `author: "@Roadless"`。
- **@blink1xxxx1** ——**静态画质 6 组**：[`S14_raw14bit_photo/`](S14_raw14bit_photo/)、[`still_sharp_heo/`](still_sharp_heo/)、[`still_ltm_micro/`](still_ltm_micro/)、[`still_chroma_rec/`](still_chroma_rec/)、[`still_jpeg_q97/`](still_jpeg_q97/)、[`still_jpeg_dezz/`](still_jpeg_dezz/)。补丁作者（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，源 `data/still_master_leica_v2_1.json`）。作者标注已写入每组模块的 `README.md`（「作者 / 来源」行）与 `<id>.json` 的 `provenance.author`（附 `source_pr_url` / `source_commit`），`data/verified_modes_manifest.json` 中这 6 条 `verified_pass_stages` 也带 `author: "@blink1xxxx1"`。
- **@blink1xxxx1** ——**蓝牙闪光灯 1 组**：[`bt_flash/`](bt_flash/)（同 PR #4 `tools/bt_flash`，head 同上）。含三份规格 `adi_ttl.json` / `ble_flash.json` / `bt_gatt.json` 与统一入口 `bt_flash_ram.py`；作者标注写入各 JSON `provenance.author` 与本目录 `README.md`；提交作者称已完成实拍（本仓无独立证据），规格描述特别注明「**效果自观**」。manifest 记于 `author_claimed_archived_stages`，不计入 `verified_pass_stages`。

## 去重与排除说明

- **ProRes / 原生菜单已去重**：与 [`prores_menu_ram/`](prores_menu_ram/) 重复的 `mlprores_hook`、`S0b_native_menu` 已移除，只保留更完善的 `prores_menu_ram/`；其中对低速卡录制与 4K ProRes 环缓冲有意义的 **Bank-7 补丁（`0x11F0ED7F8`）** 已单独建档为 [`prores_bank7_4k/`](prores_bank7_4k/)。
- **`S1_nr0_full/` 为【视频专用】**：仅视频路径 A/B 实测 PASS，静态拍照存在花屏（`photo_safe` 尚待实拍复测），禁止在拍照场景启用。
- **`S11_24k_og_100p`**：虽有 `P1057892.MOV` 几何/帧率测量记录，但因存在恶性 bug（录像/取景异常），已于 2026-12-08 按要求下架并从 `mlmode_s9.MODES` 移除（`withdrawn: true`）。
- **`S13_2kog_60p`**：`PENDING_CAPTURE`（待实拍），尚未落盘实测。
- **`S14_raw14bit_photo`**：v1/v2b/v3 三轮改**代码决策门**（`0x11C83A5B8`/`0x11C83A8B8`、`0x11C84E24C`）实测全 12-bit，判 `FAIL_NO_EFFECT_ON_SENSOR_PATH`；2026-12-15 改走 **sensor mode 数据表路径**（`still_drv_table[1]` + `still_bit_table[1]/[3]` + `GetStillFinalOutputRawBitSize`，4 qword）真机实拍 **PASS**，改判 `PASS_SENSOR_PATH_14BIT`，已归档为 [`S14_raw14bit_photo/`](S14_raw14bit_photo/)。根因：位深由 sensor mode 表项属性决定，代码门只是请求值。
- **未实测实验档**：`experimental_422_untested/`（除 `X422_4K_OG_50p`/`X422_4K_5994p` 外）、`experimental_hfr_120p_untested/`（`E1..E10`）、`mlmode_s9.py` 的 `2kog_60p` / `3kcs237_120p` / `fhd_240p` / `3k240p` / `2kog_120p_1352` / `2kog_120p_2x2`。`开发者提交/` 中的蓝牙闪光灯 PR 已于 2026-12-15 按作者 @blink1xxxx1 「已完成实拍」的声明归档为 [`bt_flash/`](bt_flash/)（本仓无独立实拍证据文件，效果自观）。静态画质修复 PR 中的 `02_真14-bit_RAW` 已于 2026-12-15 取得真机 PASS，升格为 [`S14_raw14bit_photo/`](S14_raw14bit_photo/)；该 PR 其余分组（`00_全量原版` / `01_*` 等）仍无独立 PASS。

## 静态画质 5 组升格说明（2026-12-15）

`开发者提交/静态画质修复/` 的 6 个分组里，`02_真14-bit_RAW` 已于同日升格为 [`S14_raw14bit_photo/`](S14_raw14bit_photo/)，其余 5 组（`01_HighEdgeOnly_零白边微锐` / `03_LTM_硬件3D微反差` / `04_高ISO暗部色彩恢复` / `05_IM_JPEG_超精细Q97` / `06_双重ZigZag量化表修复`）本次也在真机上取得独立实拍 PASS，分别归档为 `still_sharp_heo` / `still_ltm_micro` / `still_chroma_rec` / `still_jpeg_q97` / `still_jpeg_dezz`。`00_全量原版` 是整包原始清单，不是独立模块，不归档。

**效果自观标注（2026-12-15）**：`still_sharp_heo` / `still_ltm_micro` / `still_chroma_rec` / `still_jpeg_q97` / `still_jpeg_dezz` 五组的规格 `summary`、`note`、`README.md` 与 manifest `summary` 均特别注明「**效果自观**」——画质收益属观感口径，以实拍自观为准。`S14_raw14bit_photo` 已经实测（tag10=14 / peak 16383 等硬证据），**不标注**。

**写宽语义（本轮归档的关键差异）**：这 5 组的源数据是 `arm64` / `u32` 的 **32 位半字 edit**，不是整 qword 写。一个 8 B qword 里若只有一条 32 位 edit，另一半字承载原厂另一条真实指令，必须用 `ed <va> <8hex>` 只写那半字；只有 qword 两半都被本组 edit 覆盖时才固化成一条 `eq`。所以这 5 个模块的 `.TXT` 载荷是 `eq` 与 `ed` 混合，spec 里每个 qword 都带 `write_mode`（`qword` / `u32`）与 `writes:[{va,kind,value}]`。这与 `S14_raw14bit_photo` 的整 qword 写形态不同 —— S14 那 4 个 qword 的未触及半字本身就是目标值，可以直接整写。

**联合建议**：`still_jpeg_q97` 与 `still_jpeg_dezz` 是同一套 JPEG 编码修复的两半（一个压量化步长、一个修索引映射），单独装任一半收益都不完整，建议一起装。`still_sharp_heo` 与 `S1_nr0_full` 有 8 点同址同值，**不得混装后再声称「只装了本组」**；S1 full 的视频 PASS 不等于本组静态 PASS。

**共同后续动作**：5 组都带 `needs_trigger` —— 写完拔 USB 线后必须切换一次照片风格（如 Standard → V-Lite → Standard），强制 R2Y / LTM / ISP 重载结构，否则旧结构仍在缓存里。

## 批量自检命令

```powershell
Get-ChildItem -Directory D:\DSH\work\lumix-s9-mod\已过实拍 | ForEach-Object {
  $py = Get-ChildItem $_.FullName -Filter '*.py' | Where-Object { $_.Name -notlike 'extract_*' } | Select-Object -First 1
  if ($py) { python -X utf8 $py.FullName selftest }
}
```

单模块自检（`still_*` 系列同一套工具，目录内只有一个 spec 时自动识别）：

```bash
cd D:/DSH/work/lumix-s9-mod
for d in still_sharp_heo still_ltm_micro still_chroma_rec still_jpeg_q97 still_jpeg_dezz; do
  python -X utf8 "已过实拍/$d/$d.py" selftest
done
python -X utf8 已过实拍/still_jpeg_dezz/still_jpeg_dezz.py list   # 列出全部 still_* 模块
```
