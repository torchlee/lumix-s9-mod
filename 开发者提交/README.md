# 开发者提交 — PR #4 归档（项目实拍证据标注版）

原始归档时间：2026-12-14；证据标注同日完成。来源：https://github.com/wlxz-v/lumix-s9-mod/pull/4 。作者 blink1xxxx1，head commit `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`，target `wlxz-v:master`，PR 状态 open；11 files, +2,297/−0。适用：LUMIX DC-S9 / FW 0210 / MC8259。

## 先看证据结论（静态画质六组）

> **截至 2026-12-14，归档里没有 PR 静态画质六组中任何一组的真机静态通过记录。** 下表“证据状态”只描述主仓已经发生的事实，不把作者宣称、离线测试、写入回读或视频 PASS 当作静态实拍通过。完整依据、地址比对与定量判据见 [`项目实拍对照.md`](项目实拍对照.md)，机器可读版见 [`项目实拍证据.json`](项目实拍证据.json)。

| # | 开发者宣称 | 项目实拍证据状态（归档解读） |
|---|---|---|
| 01 | HighEdge-Only 零白边微锐 | **仅作者声明，未实拍。** 8 条全部与 S1 同址同值；3 条也是 photo_safe 成员，另 5 条不在 photo_safe。 |
| 02 | 真 14-bit RAW | **未复现。** 不在 S1；项目 S14 v1/v2b/v3 三轮拍照仍 12-bit，但 S14 测试点与 PR 不同，不能等同证伪本组，也不能当作真 14-bit 已验证。 |
| 03 | LTM 硬件 3D 微反差 | **仅作者声明，未实拍。** 不在 S1；manifest 的已验证 PASS 均为视频模式。 |
| 04 | 高 ISO 暗部色彩恢复（归档按 note 归为关闭 ChromaSupp） | **仅作者声明，未实拍。** 2 条都在 S1 与 photo_safe 中；“高 ISO 暗部恢复”是作者卖点/语义解读，不是独立验收结论。 |
| 05 | IM_JPEG 超精细 Q97 | **仅作者声明，未实拍。** 不在 S1；Q96–Q97 是作者对量化改动的说明，尚无本归档独立测量或静态样张结果。 |
| 06 | 双重 ZigZag 量化表修复 | **仅作者声明，未实拍。** 不在 S1；是否修复错位/对称性需 JPEG 实际输出对照，不能由写值推定。 |

主仓 `data/verified_modes_manifest.json` v1.4.2 的 14 条 `verified_pass_stages` 全以 `.MOV` 为证据（其中 `S11` 已 withdrawn，`S13` 仍 PENDING_CAPTURE）。与 PR 有交集的 `S1_nr0_full` 只有视频 A/B PASS；用户已报告其补丁态拍照花屏，替代档 `photo_safe`（18 点，不含 SPNR0/1）仍 `PENDING real-camera retest`。`S14` v1/v2b/v3 的失败是真机负面证据，详见对照文档。

### 测前隔离：不要把六组叠在 S1 / photo_safe 上

`s9_still_patch.py` 只认当前值 stock/patched，`restore` 一律把匹配的 patched qword 写回 expected，不识别安装来源。S1 full 在场时，PR 01 的 8 点已全部 patched，`apply` 不会新建隔离状态，`restore` 反而撤掉 S1 那 8 点；photo_safe 在场时，01 的 3 个重叠点和 04 的 2 个重叠点也会被 `restore` 撤掉。先由所属工具恢复统一原厂基线，再单独测一组，详见 [`项目实拍对照.md`](项目实拍对照.md) 第 5 节。

## 目录

- [`项目实拍对照.md`](项目实拍对照.md) / [`项目实拍证据.json`](项目实拍证据.json) — 项目已验证视频模式、S1/S14 真机结果、六组证据状态、逐项上机判据与隔离规则。
- [`静态画质修复/`](静态画质修复/README.md) — `still_master_leica_v2_1` 的 6 个分项归档（逐项 `edits.json` / `edits.csv` / `README.md`）、原样全量包、`s9_still_patch.py` 工具。补丁值不改；每组 README 已标注证据与验收判据。
- [`蓝牙闪光灯/`](蓝牙闪光灯/README.md) — 机身内置 BLE 直连外置灯 + ADI TTL 全套（PR 的 `tools/bt_flash` 原件、原 docs/31 全文、`mlconsole.py`）。与静态画质共用原 PR docs/31，但这是独立功能，原复核阻塞仍在。
- [`PR4_复核结论.md`](PR4_复核结论.md) — 2026-12-14 代码复核报告：3 个阻塞、6 条应修/待补证（含已更正的笔误与统计口径）。
- [`上机实测清单.md`](上机实测清单.md) — 上机前 gate、静态分组隔离流程、逐项判据和蓝牙闪光灯门禁。
- [`上机实测记录模板.csv`](上机实测记录模板.csv) — 可复制记录行：固件/基线来源、回读、原始素材、客观指标、视觉结论、证据等级等。
- [`SHA256SUMS.txt`](SHA256SUMS.txt) — 除清单自身外本目录全部文件的 sha256。本次增补前的 40 个原文件另在仓库外做逐字节备份，不混入本清单。

## 静态画质修复分项一览

| # | 分项目录（为兼容沿用） | 证据状态 | edits | qword | VA 范围 |
|---|---|---|---:|---:|---|
| 01 | `01_HighEdgeOnly_零白边微锐/` | 作者声明；与 S1 有交集但未实拍 | 8 | 8 | 0x11D3D9F18 – 0x11D3DFF74 |
| 02 | `02_真14-bit_RAW/` | 作者声明未复现；S14 为不同点的反证 | 4 | 4 | 0x11CC29604 – 0x11E3D0E2C |
| 03 | `03_LTM_硬件3D微反差/` | 作者声明；未实拍 | 10 | 6 | 0x11D3AB6E4 – 0x11D3AB7F4 |
| 04 | `04_高ISO暗部色彩恢复/` | 作者声明；关闭 ChromaSupp，与 S1 有交集但未实拍 | 2 | 2 | 0x11D3DC4BC – 0x11D3DC6C8 |
| 05 | `05_IM_JPEG_超精细Q97/` | 作者声明；未实拍 | 5 | 3 | 0x11D33A7D8 – 0x11D33A7E8 |
| 06 | `06_双重ZigZag量化表修复/` | 作者声明；未实拍 | 109 | 58 | 0x11E5771E4 – 0x11E5773C8 |
| 合计 | | **六组独立静态 PASS：0** | 138 | 81 | |

目录名保留作者原卖点便于追溯；准确性以本表、各 README 顶部证据状态和索引中的 `display_title`/`verification_status` 为准。

## ⚠ 上机前先看代码复核的 3 个阻塞（蓝牙闪光灯）

1. 三套 hook 安装器（`hook_shutter_adi_ttl.py` / `hook_shutter_ble_flash.py` / `hotpatch_live_bt.py`）写代码后没有清 I-cache：`hotpatch_live_bt.py:170-186` 只 `dc cvau`/`dc civac`，无 `ic iallu`；ADI/BLE trampoline 无任何 cache 处理。ARM64 需在改 BL 前做 I-cache invalidate + dsb + isb（仓库已有 `mlprores.py:537` 的 0x11C339188 helper）。
2. “零地址冲突”与 `docs/04` 的现行保留区不符：ADI 的 0x11E5B4C00–0x11E5B4F5F 落在 `mlunlock_s9`；BLE 的 0x11E5B7000–0x11E5B757F 超出 `mlmode_s9` 区末尾 0x11E5B6FFF；要重新划区并改 docs/01、04、patch_inventory。
3. `s9_bt_flash.bin`（968 B / sha 8c07b1ba…）跟同 PR 的 `s9_bt_flash.c` 不是同版：0x402ae0 多写 st[3]、无源文件第 63 行的诊断计数、只比较 0xCE81（源 67 行还有 0x81CE）、两处 msleep 2000/600 对 1500/1000。需向作者要能重建该 bin 的 exact source 与 sha。

静态六组本身没有交叉 qword（已自检）；与 `tools/mlnr0_v2.py` S1 是 **10 条同址同值**（4 条名称字面相同，6 条 PR 名称多 `_OFF` 后缀），不是冲突，也不能作为 PR 静态功效或安全性的实证。完整见 [`PR4_复核结论.md`](PR4_复核结论.md)、[`静态画质修复/README.md`](静态画质修复/README.md)。
