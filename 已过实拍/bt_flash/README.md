# bt_flash —— 蓝牙闪光灯（机身直连 BLE LED 灯，零延迟快门同步）

> **作者 / 来源**：**@blink1xxxx1**（[wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4) `tools/bt_flash`，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`）
> **实拍状态**：提交作者 @blink1xxxx1 称已完成实拍（本归档无独立实拍证据文件，归档依据为作者声明）
> **效果自观**：本模块的闪光亮度 / 曝光 / 成片观感以实拍自观为准；本仓只做离线重组装、哈希对账与 Unicorn 单元测试。
> **性质**：100% RAM-only（钩子页 / 遥测 / 载荷全是 RAM 写入），断电即复原；不改 EEPROM、不改闪存。

原 `开发者提交/蓝牙闪光灯/` 是作者提交的原始 PR 资料；本目录是它按 `已过实拍/prores_menu_ram/` 模板落成的自包含归档：
**JSON 规格 + `.bin` 原始载荷 + 独立 `.py` 能力脚本 + 统一入口 `bt_flash_ram.py` + 本说明**。能力脚本只依赖主仓 `tools/mlconsole.py`（自动向上回溯定位）与 pip 包 `keystone-engine` / `capstone` / `unicorn`（仅离线自检）。

## 模块组成（三份能力，拆成三组规格）

| 规格 | 能力 | 钩子 / 载荷 | 大小 |
| --- | --- | --- | ---: |
| [`adi_ttl.json`](adi_ttl.json) | **ADI 自动 TTL 快门钩子**（距离 + 曝光闭环，推荐） | P06 `0x11CBFF970` 低 32 位 `bl` → `0x11E5B4C00`；trampoline + telemetry + EXP2 LUT | 400 B + 64 B + 32 B |
| [`ble_flash.json`](ble_flash.json) | **固定功率同步钩**（56 B 最小版） | 同一入口 → `0x11E5B7000`；只做 mailbox `trigger_seq++` | 56 B |
| [`bt_gatt.json`](bt_gatt.json) | **机身 `/usr/pvc/bin/bt` 活体热补丁**（BLE GATT 客户端 payload） | 968 B payload 写进 bt 进程 `.text` 空洞 `+0x27E0`，回调表 + 1-shot `printf@got.plt` 拉起 | 968 B |

> ADI 版与 56 B 版**二选一**（同一入口 `0x11CBFF970`）；`bt_gatt`（机身 bt 进程侧的 GATT 客户端）必须配合其中之一使用：前者负责「找灯、连灯、收快门计数、驱动灯闪」，后者负责「快门瞬间算光并触发」。

## 一、ADI 自动 TTL 快门钩（`adi_ttl.json` / `hook_shutter_adi_ttl.py`）

### 机制

原生实体快门路径在 `0x11CBFF970` 有一条 `bl 0x11CC29700`（`0x9400A764`）。钩子把这条指令的低 32 位改成 `bl 0x11E5B4C00`（`0x9466D4A4`），进入 RAM 跳板：

- trampoline `0x11E5B4C00`，400 B：读 `p_cur`（对焦距离）、`Tv_still` / `Av_still` / `Sv_still` / `Bv`，实时算 `bright_pct` 与固定脉宽 `pulse_ms`，写共享 BLE 邮箱 `0x10169F100`，再跳回原厂 `0x11CC29700`（原函数尾无条件 `BL` 返回，无递归风险）。
- 遥测 `0x11E5B4F00`，64 B；EXP2 查找表 `0x11E5B4F40`，32 B（16×uint16）。
- 共享邮箱 `0x10169F100`（跨核 DDR 页，**在 `mls9txt` 白名单之外，不走 `eq` 写**，由 bt 侧 payload 消费）：`magic=0x5339464C('S9FL')`、`state==4` 才有效；`+0x0C trigger_seq`、`+0x14 bright_pct`、`+0x18 pulse_ms`。

### 算光公式（常量取自脚本，非注释）

```
exp_ev     = clamp((Tv_still - 1451) + Av_still - Sv_still + fec_bias, 0, 2560)
bright_pct = clamp(cal_k * 2^(exp_ev/256) / clamp(p_cur, 100, 8000)^2, 15, 100)
环境光补光：Ev_still = Tv + Av - Sv；Bv >= Ev_still 时 bright_pct >>= 2；Bv >= Ev_still - 256 时 >>= 1
```

默认 `DEFAULT_CAL_K = 140000`、`DEFAULT_FEC_Q8 = 0`、主脉宽 `MAIN_MS = 200`。

### 关键地址

| 名称 | 地址 | 备注 |
| --- | --- | --- |
| `HOOK_VA` | `0x11CBFF970` | P06；原 `bl 0x11CC29700` → 新 `bl 0x11E5B4C00` |
| `TRAMP_VA` / `TELEM_VA` / `LUT_VA` | `0x11E5B4C00` / `0x11E5B4F00` / `0x11E5B4F40` | scratch-menu 写窗 |
| `PCUR_VA` / `PINF_VA` | `0x1166FE630` / `0x1166FE7E4` | 对焦距离 / 镜头信息 |
| `BV_VA` / `TV_VA` / `AV_VA` / `SV_VA` | `0x1162274B8` / `0x1162E5246` / `0x1162E5250` / `0x1162E529E` | 曝光寄存器（P05） |

### 已知事项（照实登记）

- `--cal` 的 argparse 帮助仍写 default 10000，代码实际常量是 140000，以代码为准。
- 默认 `fec_bias=0`；脚本内置的 7 组 Unicorn 单测都显式传 `fec=-179`（-0.70 EV），默认路径未单独入测。
- 文件头注释的 `0x11E5B4800` / `0x11E5B4B00` 是旧地址，实际以常量 `0x11E5B4C00` / `0x11E5B4F00` 为准。
- 三套钩子的写路径未见 I-cache 维护指令（`ic iallu` / `ic ivau`），属历史复核意见，见 `开发者提交/PR4_复核结论.md`。

## 二、固定功率同步钩（`ble_flash.json` / `hook_shutter_ble_flash.py`）

56 B × 14 条指令 @ `0x11E5B7000`：`stp x29,x30,[sp,#-0x10]!` → 构造 `x9=0x10169F100` → `dc civac x9; dsb sy` → `ldr w10,[x9,#0xc]; add w10,w10,#1; str w10,[x9,#0xc]` → `dc civac x9; dsb sy` → `bl 0x11CC29700` → `ldp; ret`。

- 只负责「每次快门 `trigger_seq++`」，亮度与脉宽取邮箱当前值（bt 侧默认 100% / 200 ms）。
- 不检查邮箱 `magic` / `state==4`：灯未就绪时按快门也会让计数递增（历史复核意见）。
- 入口字：原厂 `0x9400A764` → `0x9466DDA4`。`--dry-run` 仅离线校验（脚本内不打印反汇编）。

## 三、机身 bt 进程活体热补丁（`bt_gatt.json` / `hotpatch_live_bt.py`）

- 目标：`/usr/pvc/bin/bt`（Android 7 Fluoride，非 PIE ARM64，加载基址 `0x400000`，开机由 `nwa` 预拉起常驻）。
- `hotpatch_live_bt.py` 用 RTOS 扫描 stub（`STUB_VA=0x11E5B7400`、`OUT_VA=0x11E5B7500`，等待函数 `WAIT_FNPTR=0x11E0BC820` / 原厂 `WAIT_STOCK=0x11CA5B780`）在 `0x103700000..0x10D700000` 运行时定位 bt 的 text 基址、COW `.got.plt` 与 `.bss`，不假设固定基址。
- 写入：968 B payload `s9_bt_flash.bin` → `bt_base + 0x27E0`（未使用工厂射频测试洞）；回调表 `0x17B90←0x402AD4`、`0x17B98←0x402B14`、`0x17C68←0x402B38`；入口 `bt_base+0x65A0` 低 32 位改成 `bl SYM_SPAWN 0x4027E0`（原厂 `bl 0x401880` = `0x97FFECB8`，运行时重算）；`bt_data+0x1F8`（`printf@got.plt`）← `SYM_SPAWN` 作 1-shot 触发，回调内恢复原厂 libc `printf` 并存 `bt_bss+0xF10`。
- 目标灯 MAC：`--mac AA:BB:CC:DD:EE:FF` 在内存里改 4 处 —— `+0x3B8` 6 B 原始 MAC、`+0x30C` movz lo16、`+0x310` movk hi16、`+0x320` movz b45。改的是 payload 副本，磁盘上的 `s9_bt_flash.bin` 保持 PR 原版。
- 用法：`--mac` 必填；相机菜单点一次「蓝牙 → 配对」或开关蓝牙，3~5 秒自动连灯。

### 已知事项（照实登记）

- 历史复核（`开发者提交/PR4_复核结论.md`）：磁盘上 `s9_bt_flash.bin`（sha256 `e38024c4…c457`）与同 PR 的 `s9_bt_flash.c` 不是同一版（`0x402ae0` 多写 `st[3]`、`0xCE81` vs `0x81CE`、`msleep 2000/1500`、`600/1000` 不等）；本归档保留 PR 原版 bin（与 PR 一致），源码仅作参考、不用于重建 payload。
- `hotpatch_live_bt.py` 没有 `--restore` / undo，且只回读 GOT 一处。
- bt 进程重启（Wi-Fi 重启 / 断电 / 拨电源 OFF）后热补丁失效，需重新执行。

## 地址冲突与「卡模块」组合提示

- ADI 三块 scratch `0x11E5B4C00..0x11E5B4F5F` 落在 `mlunlock_s9` 保留区 `0x11E5B4000..0x11E5B5FFF` 内；56 B 版 `0x11E5B7000..0x11E5B7037`、stub `0x11E5B7400..0x11E5B76FF` 越过 `mlmode_s9` 末尾 `0x11E5B6FFF`。**做组合卡模块时必须为这套 BT 闪光灯重新划区或二选一，不能与同址占用者直接叠装。**
- 钩子入口 `0x11CBFF970` 与其它快门钩互斥；ADI 脚本安装时会先写回原厂再挂钩（会接管已装的 BLE hook），且其 preflight 的合法字集合还包含 `0x11E5B7000` / `0x11E5B6800` / `0x11E5B6000` / `0x11E5B4800` / `0x11E5B4000` / `0x11E5B4400` 等其它挂钩目标。
- `mls9txt.check_writable` 实测：`0x11CBFF970`(4 B)→P06；ADI 三块→scratch-menu；`0x11E5B7000`(56 B) / `0x11E5B7400`(768 B)→scratch-ctu；`0x10169F100`→WriteError（不在白名单，跨核 DDR 邮箱，由 bt payload 侧访问）。

## 统一入口 `bt_flash_ram.py`

```powershell
cd D:\DSH\work\lumix-s9-mod\已过实拍\bt_flash
python -X utf8 bt_flash_ram.py selftest                      # 离线全量自检（规格/哈希/keystone 重组装/MAC 注入/Unicorn 7 例）
python -X utf8 bt_flash_ram.py gatt  --mac 02:BA:66:11:22:33 --dry-run
python -X utf8 bt_flash_ram.py gatt  --port COM4 --mac 88:25:93:00:00:01      # 1) 先热补丁机身 bt
python -X utf8 bt_flash_ram.py apply --mode adi --port COM4                  # 2) 再挂 ADI 快门钩（或 --mode ble）
python -X utf8 bt_flash_ram.py status --mode adi --port COM4                 # 读遥测
python -X utf8 bt_flash_ram.py fec --port COM4 -0.7                          # 在线曝光补偿 EV
python -X utf8 bt_flash_ram.py cal --port COM4 140000                        # 在线校准系数
python -X utf8 bt_flash_ram.py restore --mode adi --port COM4                # 写回原厂 BL（断电也复原）
```

> 端口默认 `COM4`；上机前确认 HJ Shell 已在服务模式就绪，写完拔 USB 后建议完整断电重启再复测。

## 归档清单与哈希（sha256）

| 文件 | 大小 | 说明 |
| --- | ---: | --- |
| `hook_shutter_adi_ttl.py` | 17615 B | ADI 版能力脚本（原样复制，只改导入定位 + README 指针） |
| `hook_shutter_ble_flash.py` | 4696 B | 56 B 固定功率能力脚本 |
| `hotpatch_live_bt.py` | 11077 B | bt 进程热补丁脚本 |
| `test_bt_mailbox.py` | 4512 B | bt 载荷邮箱布局测试 |
| `s9_bt_flash.c` / `s9_bt_flash.ld` | 6261 / 764 B | 载荷源码与链接脚本（参考，bin 为准） |
| `docs_31_原始PR说明.md` | 9844 B | 原 PR docs/31 全文 |
| `s9_bt_flash.bin` | 968 B | `e38024c4902d357ca817603d3c93ebfac7e87c2b24f2fed1ae3b4d827768c457` |
| `adi_ttl_tramp.bin` | 400 B | `4356ef88893ed5425aeadf4d7b1809d24c18317a86b3d62e9e08f4ccfc31f977` |
| `adi_ttl_telem.bin` | 64 B | `91a7300b418711f7c1129784e14acbfa884e751a084ca369c2f59faada56905a` |
| `adi_ttl_lut.bin` | 32 B | `0b075fdae80fff7431d1ad4f9db73bb4221f8d94abcfff546947052b4697b69b` |
| `ble_flash_tramp.bin` | 56 B | `7b6cf88f99fba5a24a248ffd296cdb28987cb2b09649322b04a24c0d405dd2c3` |

`adi_ttl_tramp.bin` / `adi_ttl_telem.bin` / `adi_ttl_lut.bin` / `ble_flash_tramp.bin` 由主仓 `tools/_gen_bt_flash.py` 调本目录脚本的 `build_*()` 现场重组装生成；重跑 `python -X utf8 tools/_gen_bt_flash.py --check` 可无写盘复验。

## 离线自检结果

- `python -X utf8 bt_flash_ram.py selftest` → **PASS**：三份 JSON 的 author / 「效果自观」四处字段齐全；5 个 blob + payload 的 size/sha256 全部对账；keystone 重组装 400/64/32/56 B 与归档 bin 逐字节一致；入口 BL `0x9400A764 → 0x9466D4A4`（ADI）/ `0x9466DDA4`（BLE）；MAC 注入 4 处覆盖；ADI Unicorn 7 组全过（trig=11，bright 15/28/91/28/55/15%；BT Off 回退 trig=10 bright=100%）。
- `python -X utf8 hotpatch_live_bt.py --dry-run --mac 02:BA:66:11:22:33` → `[DRY-RUN] Patched 968 B payload for MAC 02:BA:66:11:22:33`。

## 作者标注

- **mod / payload / 实拍声明**：**@blink1xxxx1**（`https://github.com/blink1xxxx1`），来源 [wlxz-v/lumix-s9-mod PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4) `tools/bt_flash`，head `eed6470bb2e9d53f521ecbc471a5e8187e7d0012`。
- **归档 / 规格整理**：@Roadless（2026-12-15 按用户指示从 `开发者提交/蓝牙闪光灯/` 转入 `已过实拍/`，改写为 JSON 规格 + bin + 工具模板）。
- **效果自观**：作者称已完成实拍；闪光亮度、曝光与拍摄观感以实拍自观为准。
