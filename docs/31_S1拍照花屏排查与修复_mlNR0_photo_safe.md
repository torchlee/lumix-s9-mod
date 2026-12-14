# 31 · S1_nr0_full 拍照花屏排查与修复（photo_safe 分档 · 2026-12-12）

## 1. 现象与对照

- 用户实测：S1_nr0_full 补丁态下**拍照（静态）存在花屏 BUG**；同补丁态视频 A/B（P1057853/54）此前 PASS。
- 台账复核：docs/02 与 data/verified_modes_manifest.json 中 S1 的全部证据均为**视频载体**（MOV ffprobe + 块配对 A/B），无任何静态照片验证记录 —— 拍照路径从未被验收，属首次暴露的覆盖缺口。

## 2. 静态根因分析（P06 反汇编）

28 条补丁按消费管线归类：

| 组 | 地址 | 写入语义 | 拍照路径风险 |
|---|---|---|---|
| tdnr AlphaSel/AlphaVal (4) | 0x11D37BA24..A50 | 强制 ALPHASEL=1 + ALPHAVAL 全 FF（直通） | 低：仅改变融合权重，非结构写 |
| tdnr 权重入口 (1) | 0x11CB58024 | mov w0,#0 → 分支 x4=0xFFFFFFFF → 全表钳 0x7FF | 低：纯数值钳位，无结构写 |
| **SPNR0/SPNR1 (2)** | **0x11D37D110 / 0x11D37D11C** | **改写传给共享打包助手 0x11D3E48A0 的模式字节**（+0x680/+0x700 寄存器组，w1=mode 经 ubfiz x20,x1,#0xc,#8 选择 4KB 寄存器 bank） | **高：该 helper 被视频管线（0x11CB5B550）与其它路径（0x11D11EDD8 经 0x11D37D530）共用；照片打包流程若走同一 helper，强改 mode 字节可让打包器按错误布局填 SPNR 区 → 花屏** |
| nr2d / sharp / chroma (21) | 0x11D3D9F18..0x11D385704 | str wzr 清零寄存器或 nop 掉 bfxil 使能位 | 低：只写 0/关使能，不会产生非法结构 |

结论：**唯一能产生"花屏"级结构破坏的补丁点是 SPNR0/1 两点**（其余 26 点只写零值或关使能位，语义上不可能造成数据错位）。拍照花屏与此判定一致：照片管线复用 3DNR 模块的 SPNR 寄存器组打包函数，强制 mode=0 破坏了照片管线期望的寄存器布局。

## 3. 修复（P7 最小增量 · 可逆性优先）

tools/mlnr0_v2.py 升级：SPNR0/1 从 tdnr 组拆出为独立 spnr 组（2 条指令），新增分档：

| profile | insns | qwords | 用途 |
|---|---:|---:|---|
| full | 28 | 28 | **视频全链路（与 v1.x 完全等价，历史行为不变）** |
| nr | 20 | 20 | 视频降噪组（含 spnr，行为不变） |
| **photo_safe** | **18** | **18** | **拍照安全档：tdnr+nr2d+chroma，不含 SPNR —— 拍照/视频通用，先装这个验证拍照** |
| sharp / tdnr / chroma / minimal / spnr | 8/5/10/8/2 | 同 | 细分测试档（tdnr 现在不含 SPNR） |

- selftest 28/28 全 PASS（离线字节/汇编双重校验）。
- 回滚不变：任一 profile restore + 扣电池 5s 全复原；photo_safe 与 full 的 qword 集合为包含关系，full→photo_safe 需先 restore（preflight 会拦截混合态）。

## 4. 真机验收流程（拍照复测）

1. python -X utf8 tools/mlnr0_v2.py restore --profile full --port COM3（若当前为 full 态）→ 复核 PATCHED=0。
2. python -X utf8 tools/mlnr0_v2.py install --profile photo_safe --port COM3 → 18 SET。
3. 切一次 Photo Style 触发 ISP 重载。
4. 同机位拍静态 3 张（高 ISO 6400 优先）+ 录一段视频复核仍有效：
   - 拍照无花屏、回放正常 → 修复确认，photo_safe 收编为拍照推荐档；
   - 拍照仍花屏 → SPNR 排除，升级排查 3DNR_Weight_Max（单点 restore 后逐点二分，5 点 tdnr → 1 点权重）。
5. 结果记入 manifest（pending_verification_stages）与 docs/23。

## 5. 教训（并入共性 P1/P9）

- ISP 补丁的"共享打包助手"（0x11D3E48A0 类）是视频/拍照路径的**公共下游**：任何改写其入参语义的补丁点都必须按消费管线分档验收，不能以单一视频 A/B 代表全管线。
- 验收矩阵今后必须含**拍照载体**（JPEG/RAW 计数 + 回放核验），不能再"视频 PASS = 档位 PASS"。
