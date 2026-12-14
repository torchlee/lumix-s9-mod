> ⚠ **归档旧版（2026-12-15）**：本目录是仓库根旧独立副本 `prores_menu_ram/` 的原样归档，仅备查。
> 正式模块为 `已过实拍/prores_menu_ram/`（模板，带作者标注、已同步 manifest 与更完整的说明）；本目录内的脚本硬编码旧相对路径，不保证可直接运行，也不应再作为入口使用。

# prores_menu_ram —— 机内 RAM 版「ProRes 菜单追加 + All-Intra 一同解锁」

把两个机内 RAM 补丁从 BSE 项目（`D:/DSH/work/lumix-s9-bse/plugins/registry.json` 的
`prores_add` 与 `alli_menu` 插件）提取出来，落成 lumix-s9-mod 里的一个自包含模块：
数据 + 工具 + 说明。运行期**不依赖 BSE 仓库**，只依赖本仓库自己的 `tools/`
（`mlconsole` / `mlprores` / `mls9txt` / `s9direct`）。

| 目标 | 干什么 | 上机记录（BSE 台账） |
| --- | --- | --- |
| `prores` | 在「录制文件格式」列表里**追加** ProRes（保留 MP4 Lite） | 第 10 轮 `APPLY applied=10 skipped=3 errors=0`；切一次格式后 MP4 Lite 与 ProRes 并存（实机确认） |
| `alli` | 在 MOV 录制质量列表里**追加** 43 档 All-Intra | `apply alli_menu applied=4`；All-I 43 档出现在列表底部（实机确认，没有独立 All-Intra 格式项——这是预期形态） |

- 机型 / 固件：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- 性质：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- 默认动作（`apply` / `unlock`）= **两个目标一起打**；单目标用 `--target prores|alli`

## 机制

### prores：追加一项格式，不顶掉 MP4 Lite

原厂「录制文件格式」Slot 0 表在 `0x10F9FEF20`（P05，文件偏移 `0xD9120`），16 B 一条，
首 qword = `0x0004_00XX`（`XX` = 格式 ID），`0x0000FFFF` = 结束项：

| 原厂表 @0x10F9FEF20 | 新表 @0x11E5B5F00（RAM scratch） |
| --- | --- |
| `0x0004000B` MP4 Lite | `0x0004000B` MP4 Lite（槽 0 不动） |
| `0x00040005` | `0x00040005` |
| `0x00040006` | `0x00040006` |
| — | **`0x00040009` ProRes（追加的第 4 项）** |
| `0x0000FFFF` 结束 | `0x0000FFFF` 结束 |

整段表复制到 RAM scratch `0x11E5B5F00`（80 B = 5 条 × 16 B），在结束项之前插入 ProRes，
再把 **10 个指向原表的指针改指新表**。另带 3 个尺寸 / Bank 闸门。

与 `mlunlock_s9` 的 `prores_fmt_slot` 的区别：后者是**原地替换**
（`0x10F9FEF20` 的 `0x0004000B` → `0x00040009`，会把 MP4 Lite 顶掉）；
本模块是**追加**。两者都决定格式表来源：apply 本模块后 `fmt_slot` 的效果被指针改指屏蔽，
`restore` 后恢复。

### alli：扩展菜单表 + 指针切换 + 两个速率门禁

原厂菜单表 `0x10FA00FB0`（P05，142 行 × 12 B，`<III`：qid / 6 / freq，表尾 `0x0000FFFF` 终止行）
整段复制到 RAM scratch `0x11E5B4000`，**追加 43 行 All-Intra**，再把 2 个指针
（`0x11C44BA70` / `0x11C93F298`）改指新表；另带 2 个 All-Intra 速率门禁
（`cmp w0,#799` → `cmp w0,#4095`）。

表长 = 142×12 + 43×12 + 12 = 2232 B，补齐到 **2240 B**（140 个 16 B 槽）。

> **与本仓 menu 包是同一套东西**：`mls9txt.menu_table_blob()`（`S9_MENU` 包）返回的
> 2240 B 与本模块提取出的表**逐字节一致**；2 个门禁就是 `mlunlock_s9` 的
> `alli_rate_gate_1` / `alli_rate_gate_2`；2 个指针就是 `MENU_PTR_BUILDER_VA` /
> `MENU_PTR_WL_VA`。所以：
> - `apply --target alli` 与 `s9direct.py install --pack menu|daily` **幂等**
>   （预检把「已是 PATCHED」「表已是本表」视为通过）；
> - `restore --target alli` 会把 menu 包**一并撤掉**——所以 `restore` 默认只还原 prores。

## 地址表

### prores（13 个 qword + 80 B 表）

| 地址 | 分区 | stock | patch | 作用 |
| --- | --- | --- | --- | --- |
| `0x11C99E7D0` | P06 | `0x54FFFDA97100101F` | `0x54FFFDA97100201F` | `prores_sizegate_fmt9`：`cmp w0,#4` → `cmp w0,#8` |
| `0x11C99E7F8` | P06 | `0x54FFFE097100101F` | `0x54FFFE097100201F` | `prores_sizegate_alt`：同型尺寸门禁 |
| `0x11F0ED7F8` | P09 | `0x1A80002152A81801` | `0xD503201F52A81801` | `prores_bank7_4k`：高 32 位（+4）`csel` → `nop` |
| `0x10F9F09A8` | P05 | `0x000000010F9FEF20` | `0x000000011E5B5F00` | 格式表指针 |
| `0x10F9F2CC8` | P05 | 同上 | 同上 | 格式表指针 |
| `0x10FA077B0` | P05 | 同上 | 同上 | 格式表指针 |
| `0x11C44B840` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11C4F16A8` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11C52B8B8` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11C58FA58` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11C918898` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11CBD9D58` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11CBE41F0` | P06 | 同上 | 同上 | 格式表指针 |
| `0x11E5B5F00` | scratch-menu | 全 0 | 80 B 新表 | `fmt_table_ram`，sha256 `60f46d019c5ab865…` |

3 个闸门与 `mlunlock_s9` 的三个 gate **同址同值**，可与 `s9direct.py install --pack gates|daily` 叠加。

### alli（4 个 qword + 2240 B 表）

| 地址 | 分区 | stock | patch | 作用 |
| --- | --- | --- | --- | --- |
| `0x11C99E810` | P06 | `0x54FFFE28710C7C1F` | `0x54FFFE28713FFC1F` | `alli_rate_gate_1`（菜单门禁）：`cmp w0,#799` → `cmp w0,#4095` |
| `0x11C9A06E0` | P06 | `0x1A9F97E0710C7C1F` | `0x1A9F97E0713FFC1F` | `alli_rate_gate_2`（录制门禁）：同上 |
| `0x11C44BA70` | P06 | `0x000000010FA00FB0` | `0x000000011E5B4000` | 菜单表指针（builder） |
| `0x11C93F298` | P06 | `0x000000010FA00FB0` | `0x000000011E5B4000` | 菜单表指针（wl） |
| `0x11E5B4000` | scratch-menu | 全 0 | 2240 B 新表 | `menu_table_ram`，sha256 `eb0502439b3b9671…` |

两张表不重叠（`0x11E5B4000..0x11E5B48BF` vs `0x11E5B5F00..0x11E5B5F4F`），
闸门与指针也互不重叠——合并写入不会互相踩。

## 一同解锁的写入顺序

`unlock`（= `apply --target both`）共 **307 条 eq**，约 47 秒：

1. 全部表：prores 表 10 条 + alli 表 280 条
2. 全部 gates：prores 3 条 + alli 2 条
3. 全部 pointers：prores 10 条 + alli 2 条（**最后切**）

指针最后切是有语义的：相机随时可能重读格式表 / 菜单表，此刻新表必须已经完整落好。
还原反序（指针先复原 → gates → 表清零），绝不让指针指向被清空的表。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 表结构 / stock 值与固件镜像比对 / 与本仓 menu 包交叉核对）
python -X utf8 prores_menu_ram/prores_menu_ram.py selftest

# 看当前状态（逐条 STOCK / PATCHED / OTHER + 表）
python -X utf8 prores_menu_ram/prores_menu_ram.py status --port COM3
python -X utf8 prores_menu_ram/prores_menu_ram.py status --port COM3 --quick   # 表只抽样读

# 一同解锁（默认就是两目标）
python -X utf8 prores_menu_ram/prores_menu_ram.py unlock --port COM3
python -X utf8 prores_menu_ram/prores_menu_ram.py unlock --dry-run            # 只打印 307 条 eq

# 单目标
python -X utf8 prores_menu_ram/prores_menu_ram.py apply --target prores --port COM3   # 23 条
python -X utf8 prores_menu_ram/prores_menu_ram.py apply --target alli   --port COM3   # 284 条

# 只校验
python -X utf8 prores_menu_ram/prores_menu_ram.py verify --port COM3

# 还原（默认只还原 prores；--target alli|both 会撤掉本仓 menu 包，工具会先警告）
python -X utf8 prores_menu_ram/prores_menu_ram.py restore --port COM3
python -X utf8 prores_menu_ram/prores_menu_ram.py restore --target alli --keep-blob --port COM3
```

耗时提示：All-Intra 表 2240 B = 140 条 `dq`，串口全量读约 **100 秒**；所以
**预检只抽样**（首 / 中 / 尾三个 16 B 窗口，约 2 秒），**回读校验默认全量**，
加 `--quick` 改成抽样。

## 护栏与判据

- 写前 `s9direct._check_camera`：`version` 必须同时含 `DC-S9` 与 `0210`，否则直接退出。
- 写前预检：每个 qword 必须**各自**是 stock 或 patch，表区必须是全 0 或本模块的表；
  任何一条不满足就 **ABORT，不写任何字节**（返回码 2）。
- 每条写都过 `s9direct.validate`：EEPROM 禁区 + `mls9txt.check_writable` + 8 B 对齐。
- 回读按 16 B 块读再切（相机 `dq` 只吃 16 B 对齐地址，prores 的 13 个 qword 里有 10 个在 +8）。
- `apply` / `verify` 成功判据：qword 全 PATCHED **且** 表逐字节一致。
- `restore` 成功判据：qword 全 STOCK **且** 表全 0（`--keep-blob` 时不查表）。
- 跨目标护栏（selftest）：两张表区间不重叠、qword 地址不重复、合并计划过 `validate`。
- `needs_trigger`：打完要在相机菜单里**切一次录制格式 / 录制质量**（或退出重进菜单），让 UI 重读表。

## 文件

| 文件 | 说明 |
| --- | --- |
| `prores_add.json` | prores 规格：13 个 qword + 80 B 表 + 语义 + provenance（`qwords` / `blobs` 字段名沿用 BSE registry） |
| `prores_add_blob.bin` | 新格式表原始字节（80 B） |
| `alli_add.json` | alli 规格：4 个 qword + 2240 B 表 + 语义 + provenance |
| `alli_menu_table.bin` | 新菜单表原始字节（2240 B） |
| `prores_menu_ram.py` | 工具：`selftest` / `status` / `apply` / `unlock` / `verify` / `restore` |
| `extract_from_bse.py` | 一次性取数脚本（从 BSE registry 生成上面四个数据文件），运行期不需要 |
| `README.md` | 本文件 |

## 复核记录（2026-12-12）

- `selftest`：**PASS（OK 67 / FAIL 0）**
  - prores：13 个地址全部可写且 8 B 对齐；表与 `data_hex`/sha256 一致；槽 0 = MP4 Lite、
    第 4 项 = ProRes、结束项齐全；新表前 3 项与原厂表逐字节一致；apply / restore 各 23 条过 `validate`；
    13 个 stock 与分区 05/06/09 镜像逐字节一致。
  - alli：4 个地址全部可写且 8 B 对齐；表 2240 B 与 `data_hex`/sha256 一致；
    行数 = 原厂 142 + 追加 43 + 终止行；**前 142 行与原厂菜单表 `0x10FA00FB0`（P05）逐字节一致**；
    原厂表尾终止项在位；**与 `mls9txt.menu_table_blob()` 逐字节一致**；
    apply / restore 各 284 条过 `validate`；4 个 stock 与分区 06 镜像一致。
  - 跨目标：两张表区间不重叠；合并 apply / restore 各 307 条过 `validate`。
- `unlock --dry-run` / `apply --target prores|alli --dry-run` /
  `restore [--target alli|both] [--keep-blob] --dry-run` 输出核对无误。
- 未上机（本次只做离线提取与自检）；未提交（工作区已有其它暂存改动，未获授权不提交）。
