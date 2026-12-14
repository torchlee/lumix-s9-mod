# Route A 决策门定位 · 阶段二：sRawBitInfo 构造器（0x11C83A4A0）全路径解析

日期：2026-12-12 ｜ 承接 docs/34（阶段一）与 S14 两轮真机 FAIL

## 1. 背景与问题

S14 v1/v2 两轮补丁真机判定均 FAIL（P1057951/P1057952 过曝帧 max=4095）。v2b 补丁点：0x11C83A588 / 0x11C83A6D8 / 0x11C83A90C（硬编码 0xC→0xE）、0x11C83A5B8 / 0x11C83A8B8（movz #2→#3）、0x11C83A5DC / 0x11C83A670（nibble 分支重定向）。

本轮对构造器 0x11C83A4A0 全函数反汇编（312 条指令）逐路径分析，找到 v2b 无效的结构性解释。

## 2. sRawBitInfo 字段布局（修正版）

构造器写入目标 x19（结构最终并入 ccd_mon_out+0xBC0 的 sRawBitInfo，调试 dump 消费）：

| 偏移 | 字段（按 dump fmt 顺序推断） | 填写代码 | 值 |
|---|---|---|---|
| +0x00 | eStillSensorMode | 0x11c83a530 str wzr | 0（固定） |
| +0x04 | eStillFinalOutputRawBitSize? | 0x11c83a534 bl 0x11cc29500(w0=0x20000, w27) | EEPROM nibble 0x10F818B14 选择 |
| +0x08 | 位深主决策字段 | 路径A: query(3)=14；路径B: csel 16/12 | 见 §3 |
| +0x0C | ePpmWriteRawCompress | 0x11c83a57c / 0x11c83a71c | 0/1 |
| +0x10 | sPpmWriteYc.eFormat | 0x11c83a58c stp | 1 |
| +0x14 | sPpmWriteYc.eBitSize | 0x11C83A588 mov w1,#0xC | 12（YC/JPEG 位深！） |
| +0x18 | 枚举（v1 补丁点 0x11C83A5B8） | mov w0,#2 | 2 |

关键修正：0x11C83A588 的 0xC 是 sPpmWriteYc.eBitSize（YC 通道，JPEG/预览），不是 RW2 写入位深。v2b 改它不影响 RAW。

## 3. 位深主决策网络（[x19+8]）

### 路径A（0x11cb9e640 == true，读 [ctx+0x28]→[+0x1b] RAM 标志）

0x11c83a54c: mov w0,#3  →  bl 0x11cc2b900（bitdepth 查表）→ str [x19,#8] = 14。查表函数：cmp w0,#4; b.hi 默认 0xC; ldr w0,[0x11e3e1348 + w0*4]。表 0x11e3e1348 = [8,10,12,14,16,0]（P06 rodata，文件偏移 0x20ab348）。query(3)=14、query(4)=16。路径A 下 [x19+8] = 14，随后 0x11cc2ba60 clamp ≤16。固件决策图里本来就存在 14bit 分支。

### 路径B（0x11cb9e640 == false）

0x11c83a6c8: bl 0x11cc96110（recmode 状态机：[g+0x1ff]∈{3,4} 且 [g+0x10c]==9）；0x11c83a6d4 mov w0,#0x10（16）；0x11c83a6d8 mov w1,#0xc（12，v2b 补丁点）；0x11c83a6dc csel（状态机真且 w22 ? 16 : 12）→ str [x19,#8]。

### EEPROM 覆盖层

[x19+4]：0x11cc29500 读 EEPROM 0x10F818B14 nibble（0/1→8，5→16 等）。[x19+0x14] 及 0x11c83a5d0 nibble 分支读 0x10F818B00 bits[3:0]/[7:4]/[11:8]（实测全 0 → 默认 12）。

## 4. v1/v2 失败的结构性解释与矛盾

v2b 三个 0xC→0xE 点中 0x11C83A588 是 YC 字段（无关）；0x11C83A6D8 是路径B 的 12 分支。若 S9 拍照走路径A（[x19+8] 本来=14），则 v2b 全部补丁点都不在生效路径上，且 14 已在结构里而文件仍 12bit → 说明 RW2 写入位深另有真源，或该结构被下游重填/忽略。

两个待验证假设：H1（字段错位）：[x19+8] 不是 RW2 写入位深，真字段是 [x19+4]（EEPROM 可选）或下游从 stream_source.bit_width 另取（0x11d071xxx 流计算器，字符串 'stream_source.pict[i].read_data_info.source_sensor.format.bit_width' @0x11e4d2ff8）。H2（下游重填）：拍摄管线启动时 sRawBitInfo 被流计算器重算覆盖。

## 5. v3 补丁候选（先验证消费链再上机）

1. 强制 [x19+8]=14：0x11C83A6D4 mov w0,#0x10 → #0xE 与 0x11C83A6D8 → #0xE（路径B 两分支都改 14）；路径A 已是 14。
2. 表改写：RAM 中 0x11e3e1348 表的 [2]=12 改 14（若消费链用 query(2)）。
3. 前置验证（离线）：找 [x19+8] 的消费者——sRawBitInfo 落在 ccd_mon_out+0xBC0，搜索读取 [base+0xBC8] 的代码，确认是否进 PPM/RW2 打包而非仅调试 dump。

## 6. 本轮方法学备忘

字面量池：adrp(页) + ldr [页,#imm]（已验证 0x11CC2B920→0x11e3e1348）。pred 家族 0x11cb9e2b0..0x11cb9f2c0 全是 [ctx+0x28]→[+n] 型 RAM 标志读取。0x11cc96110/0x11cc96490 是 recmode 状态机查询。disasm 输出统一落 D:/DSH/dis_*.txt 再 head。

## 7. 阶段二补遗：sRawBitInfo 消费链判定（H1 证实）

对 [x19+8]（=ccd_mon_out+0xBC8）做了全镜像读者扫描（imm12=0x2F2 精确匹配）：

- 读者仅 6 处：0x11d18f13c/0x11d18f140、0x11d1bd590/0x11d1bd594、0x11d30f48c/0x11d30f490。逐点验证：每处前面 0x50 字节内都有 bl 0x11c336b0c（日志函数指针获取）+ blr x5 的 printf 型调用——全部是调试/trace 打印，零业务消费者。
- 写者 2 处：0x11ca9165c（栈上 str w0,[sp,#0xbc8]，请求结构构造，值来自 w0+1 递增——是别的字段不是位深）与 0x11d3ac4a0（构造器自身写入）。

结论：H1 证实——sRawBitInfo（含构造器 0x11C83A4A0 全部位深逻辑）只是给调试 dump / trace 日志的镜像报告结构，不进 RW2 打包路径。这就是 v1/v2 改它无效的根本原因，也是"改了枚举/常量但传感器仍读 12bit"的结构性解释。

真源头收窄为两条候选（v3 攻向）：

1. 0x11d071xxx 流配置计算器（字符串 0x11e4d2ff8 stream_source.pict[i].read_data_info.source_sensor.format.bit_width；xref 0x11d071394/0x11d07593c）——拍照管线从 stream_source 取位宽的地方。
2. 传感器驱动表：0x11cb9f260（recmode→eSensorMode 映射，表 0x11e3cd960，含 0x0e/0x11/0x17 等模式枚举；u16 fps 表 0x11e3d0a30 含 5994/2997/4995 等）→ eSensorMode 对应的传感器寄存器配置（含 ADC 位深）。eSensorModeRequest 字符串 0x11e3d0c98（xref 0x11cba1444/50）是模式切换入口。

下一轮 Route A：从 0x11d071xxx 反查 bit_width 的赋值者，并核对 eSensorMode 表中静态拍照所用 mode 的驱动配置位深，确定 RAM 可写的第三轮补丁点。
