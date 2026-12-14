# 蓝牙闪光灯 — PR #4 闪光灯相关集合

来源：PR #4 `feat(bt-flash,still)`，作者 blink1xxxx1，head `eed6470`。全部是 PR 原件的字节副本（`docs_31_原始PR说明.md` 是原 `docs/31_…V2.1.md` 的完整原文，含 ADI TTL 和静态画质两部分）。

## 文件清单

- `bt_flash/hook_shutter_adi_ttl.py` — 0ms 零延迟 ADI（距离+曝光）自动 TTL 闪光，400 B trampoline @ 0x11E5B4C00；支持 `--fec/--cal/--status/--restore/--test`。
- `bt_flash/hook_shutter_ble_flash.py` — 56 B 最小快门→BLE 触发 trampoline @ 0x11E5B7000（固定功率版）。
- `bt_flash/hotpatch_live_bt.py` — 活体热补丁 `/usr/pvc/bin/bt`：写 968 B payload @ 0x4027E0、改入口 BL、回调表、1-shot printf GOT；`--mac` 注入目标灯 MAC。
- `bt_flash/s9_bt_flash.c` / `s9_bt_flash.ld` / `s9_bt_flash.bin` — GATT 客户端 payload 源码、链接脚本、968 B 二进制。
- `bt_flash/test_bt_mailbox.py` — 共享邮箱 0x10169F100 监视器（`--inval`、`--fire`）。
- `bt_flash/README.md` — PR 原作者 README。
- `docs_31_原始PR说明.md` — PR docs/31 原文。
- `mlconsole.py` — 原 PR worktree 的 tools/mlconsole.py 依赖副本（让 bt_flash 里的脚本的相对 import 在归档目录也能跑）。

## 原 PR 的上机顺序（从仓库根目录）

```bash
python -X utf8 开发者提交/蓝牙闪光灯/bt_flash/hook_shutter_adi_ttl.py --test
python -X utf8 开发者提交/蓝牙闪光灯/bt_flash/hotpatch_live_bt.py --dry-run --mac AA:BB:CC:DD:EE:FF
python -X utf8 开发者提交/蓝牙闪光灯/bt_flash/hotpatch_live_bt.py --port COM4 --mac AA:BB:CC:DD:EE:FF
python -X utf8 开发者提交/蓝牙闪光灯/bt_flash/hook_shutter_adi_ttl.py --port COM4
python -X utf8 开发者提交/蓝牙闪光灯/bt_flash/hook_shutter_adi_ttl.py --port COM4 --status
```

固定功率替代：`hook_shutter_ble_flash.py --port COM4`。原说明：`hotpatch_live_bt` 后需要在相机菜单点一次「蓝牙 → 配对」或开关蓝牙，3~5 秒自动连灯。

## 复核警示（未解决，先读）

该组有 3 个阻塞：三套 hook 写代码后未清 I-cache；0x11E5B4C00–0x11E5B4F5F 与 mlunlock_s9、0x11E5B7000–0x11E5B757F 与 mlmode_s9 保留区冲突；`s9_bt_flash.bin` 与 `s9_bt_flash.c` 对不上。详见 `../PR4_复核结论.md` 与 `../上机实测清单.md` 第 0 节。未修前不要按上面的命令直接对真机执行。
