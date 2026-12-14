# PR #4 复核结论（2026-12-14）

结论：**Request changes，当前不建议合并**。方向可行，Unicorn 离线测试 7/7 过，但 3 个阻塞、6 条应修/待补证。复核基准：detached worktree 4c49722 + PR head eed6470。

> 本文保留 PR #4 代码复核意见。2026-12-14 归档补充的项目真机证据、各组状态与拟测判据另见 [`项目实拍对照.md`](项目实拍对照.md)：既有视频 PASS 不等同于这些静态组已通过，S14 的失败地址也不同于 PR 02。

## 阻塞（合并前必须修）

1. **三套 hook 都没有清 I-cache 就改 PC。** `hotpatch_live_bt.py:170-186` 的 flush_ranges 只有 dc cvau / dc civac + dsb sy，无 ic iallu / ic ivau；hook_shutter_adi_ttl.py 和 hook_shutter_ble_flash.py 全文件无 cache 指令。仓库已有可用 0x11C339188 helper（mlprores.py:537：ic iallu; dsb sy; isb; ret）。ARM64 D-cache clean 不会让 I-cache 失效，第一次跳到新 trampoline 可能执行旧指令。
2. **“零地址冲突”不成立。** docs/04:12-13 把 mlunlock_s9 保留 0x11E5B4000..0x11E5B5FFF、mlmode_s9 保留 0x11E5B6000..0x11E5B6FFF，:15 三区严格互斥。ADI 用 0x11E5B4C00–0x11E5B4D8F（400 B）、0x11E5B4F00–0x11E5B4F3F（64 B）、0x11E5B4F40–0x11E5B4F5F（32 B），全在 mlunlock_s9 保留区；BLE 用 0x11E5B7000–0x11E5B7037（56 B）、0x11E5B7400–0x11E5B749B（156 B）、0x11E5B74C0–0x11E5B74DF（32 B）、0x11E5B7500–0x11E5B757F（128 B），全越过 mlmode_s9 末尾 0x11E5B6FFF。实际 menu 表只到 0x11E5B48BF，暂未覆写；但分配表上已是别人的区，要重新划区并改 docs/01、04、patch_inventory。
3. **s9_bt_flash.bin 不是 s9_bt_flash.c 编出来的。** 0x402ae0 多写 st[3]（w5=w1|0x8000）；s9_bt_flash.c:63 的诊断计数没进 bin；只比较 0xCE81（源 :67 还有 0x81CE）；0x4029a4 mov w0,#0x7d0=2000 vs 源 :128 msleep(1500)，0x4029b8 mov w0,#0x258=600 vs 源 :131 msleep(1000)。sha 8c07b1ba… 与 GitHub 一致，但仓库源码重建不出它；要 author 交 exact source/build/sha。

## 还应修 / 待补证（6 条）

- hotpatch_live_bt.py:239-265 无 restore/undo，无 payload 回读（只 assert GOT 一处）。
- hook_shutter_ble_flash.py:42-47 的 trampoline 不查 mailbox magic/state==4，未就绪时按快门会让 tseq!=done_seq 在 state4 后立即补闪一次。
- hook_shutter_adi_ttl.py:343 valid 地址集含 0x11E5B7000 等历史 hook；已装 BLE hook 会被静默接管。
- hook_shutter_adi_ttl.py:46-47 DEFAULT_FEC_Q8=0 但 7 个测试都显式 fec=-179，默认路径未测；--cal help 10000 vs DEFAULT_CAL_K=140000；:4/:57 旧地址 0x11E5B4800/0x11E5B4B00 与 TRAMP_VA/TELEM_VA 常量不符。
- docs/31:47 说 BTGATT_DB_CHARACTERISTIC==3，source:67 与 binary 都 ==2；PR 称 81 个 P05/P06/P09 qword 实际全 P06；10 条与 mlnr0_v2 S1 同址同值重复（地址不冲突：4 条名称字面相同、6 条 PR 名称多 `_OFF` 后缀；同值不表示已实拍验收）。
- “均已实机验证” 无仓库日志/回放可核。

## 已复核通过

py_compile 全过；hook_shutter_adi_ttl.py --test 7/7 Unicorn PASSED 100%；hotpatch_live_bt --dry-run --mac AA:BB:CC:DD:EE:FF 正常；still JSON 138 edits→81 qword，无重复 VA、mask 无重叠、全 P06，六组无交叉 qword。
