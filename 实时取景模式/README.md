# 实时取景模式（Live View）

给 lumix-s9-mod 已验证的 15 条档位补上**真比例实时取景**的编码层与编写规范。

## 为什么需要这个目录

lumix-s9-mod 已验证的 14 条 + 1 条 pending 档位，`flags` **全部是 `["--no-lv"]`** —— 也就是**没有一档验证过实时取景**。
`docs/05` 记录的失败是「运行期就地改写 `0x11CC5FA74..0x11CC5FAA4` 的 13 条指令」导致 USB-CDC 立刻掉线；
但同一批实验里有 3 条失败记录明写「Live view renders correctly，只是按 REC 冻住 / 看门狗重启」——
**LV 层功能大体是对的，致命的是「改写多条指令」这个动作本身。**

XPan（S9MENU4.BIN）证明了另一条路：把被钩函数的**第一条指令**换成 1 个 4 字节 `B`（原子写），跳进模块代码，
判据不成立就 `br` 回 `address+4`，原函数体零改动。14 个这样的跳板跑通了真比例取景。
本目录把这条路做成可复用的编码层 + 规范。

## 目录结构

```
实时取景模式/
├── lvcore.py                 编码器 + 声明式 DSL + 跳板体编译器 + scratch 分配 + 安装/恢复计划
├── lvmodes.py                模式声明（ModeSpec / ModePlan）+ 参考模式 XPAN_24P + validate_all
├── lvregistry.py             台账：tier 归属 + 地址账本 + 冲突自检 + report
├── 编写规范.md               ★ 新增档位的完整规范（先读这个）
├── README.md                 本文件
├── fixtures/
│   └── xpan_forensics.json   S9MENU4.BIN 的字节级取证快照
├── tools/
│   └── extract_fixture.py    只读取证：S9MENU4.BIN → fixtures/xpan_forensics.json
└── tests/
    └── test_lvcore.py        离线单测 37 例
```

## 快速上手

```bash
cd D:/DSH/work/lumix-s9-mod/实时取景模式

python -X utf8 -c "import lvmodes; print(lvmodes.validate_all())"   # 模式声明自检
python -X utf8 lvregistry.py                                        # 台账 + 冲突自检
python -X utf8 -m unittest discover -s tests -v                      # 单测
```

生成一条模式的完整落地计划：

```python
import lvmodes
plan = lvmodes.build_mode_plan(lvmodes.get("xpan_6k_24p"), 0x11E5B7000)
print(plan.describe())
```

## 当前状态

| 项 | 状态 |
|---|---|
| 编码层 `lvcore.py` | 完成。全部编码器用 capstone 反查通过；`dc cvau` / `ic ivau` 用 S9MENU4.BIN 的 31 + 31 条真实字节反证 |
| 参考模式 `XPAN_24P` | 完成。6 条跳板全部由字面量池恢复指针反证（`resume == hook + 4`），证据等级 A（表字段语义 B） |
| 台账 `lvregistry.py` | 完成。已验证 14 条 / 探索 2 条（`xpan_6k_24p` + `S13_2kog_60p`）/ 证伪 3 条；15 档全 `--no-lv` 已确认 |
| 单测 | 37 例全绿（依赖 capstone 或 S9MENU4.BIN 的用例在缺失时自动 skip） |
| 编写规范 | 完成（`编写规范.md`） |
| **真机实测** | **后置，等主人发话**。协议见 `编写规范.md` §16（G1/G2 门槛实验 + 黄金样本） |
| scratch 候选池 `0x11E5B7000..0x11E5B8000` | **未在真机验证**，上机前必须先只读确认空闲 |

## 与 lumix-s9-mod 的关系

- 本目录**只新增文件**，不修改任何已验证文件（`tools/*`、`data/verified_modes_manifest.json`、`docs/*`）。
- `lvregistry.py` 只**读** `data/verified_modes_manifest.json`。
- 本目录不写 flash、不改 EEPROM，纯 RAM 运行期补丁，掉电即失效。

## 三条不变量

1. 一次只改被钩函数第一条指令这一个 4 字节字。
2. 只在 5 组空闲字全 0 且 LV 就绪门通过时动手。
3. 每次写后立刻 `dc cvau` / `dsb ish` / `ic ivau` / `dsb ish` / `isb` + 回读 + 原字存档。

## 相关文档

- `D:/DSH/work/magiclumix-re/docs/XPAN-LIVEVIEW-MANUAL.md`（955 行技术手册）
- `D:/DSH/work/magiclumix-re/docs/XPAN-LV-IMPLEMENTATION-PLAN.md`（243 行实现计划）
- 技能 `lumix-s9-firmware-mod` → `references/05_实时取景与跳板范式.md`
