# S6_3kog_2880_lv_3to2 —— Track D-LV · 3K Open Gate 实时取景 3:2 比例补丁层

- **机型 / 固件**：Panasonic LUMIX DC-S9（MC8259），**FW 0210**
- **性质**：100% RAM-only，断电即复原；不改 EEPROM、不改闪存
- **规格规模**：22 个 qword（scratch=0, FW=22）+ 0 个 blob（0 B）
- **来源**：`tools/mlmode_s9.py (_lv_aspect_ops(3, 2, route_3_2=True)) / docs/19 / CHANGELOG 2026-12-10`

## 实拍验证依据

- **真机实拍**：2026-12-10 在 3kog_2880 真机 PASS：38/38 回读 OK，取景窗呈 3:2（非压扁 16:9），录制与机内回放 3:2 正常
- **离线校验**：22 个 qword 与 mlmode_s9._lv_aspect_ops(3, 2, route_3_2=True) 及 P06 镜像逐字节一致

## 语义与上机要点

- **menu**：配合 S6_3kog_2880 使用（单独只改 Live View 取景比例与 letterbox 包装器）
- **warning**：运行期通过 USB 串口热写 0x11CC5FA70..AA4 会触发 USB-CDC 掉线重枚举；串口写入需断线重连（mlmode_s9.py 已内置 6 次重试），或做成后续卡模块由机内加载
- **coverage**：相同 LV 3:2 补丁理论上覆盖 3:2 Open Gate 模式，但目前真机只验证过 3kog_2880

> [!WARNING]
> **USB-CDC 热写掉线注意**：在线串口直接写 `0x11CC5FA74..AA4` 会导致相机 USB-CDC 短暂掉线重枚举；本模块最适合打包进后续**卡模块**或支持断线重连的注入流程中。

## 用法

```bash
cd D:/DSH/work/lumix-s9-mod

# 离线自检（地址护栏 / 规格自洽 / 固件镜像比对 / 交叉核对）
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py selftest

# 导出纯文本 eq 脚本（为后续卡模块做准备）
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py apply --dry-run
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py export-txt --out S6_3kog_2880_lv_3to2.TXT

# 串口直连状态 / 写入 / 校验 / 还原
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py status  --port COM3
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py apply   --port COM3
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py verify  --port COM3
python -X utf8 已过实拍/S6_3kog_2880_lv_3to2/s6_3kog_2880_lv_3to2.py restore --port COM3
```

## 文件

| 文件 | 说明 |
| --- | --- |
| `s6_3kog_2880_lv_3to2.json` | 补丁规格：qwords / blobs / 语义 / provenance |
| `s6_3kog_2880_lv_3to2.py` | 独立模块工具：`selftest` / `export-txt` / `status` / `apply` / `verify` / `restore` |
| `README.md` | 本文件 |

## 作者标注

- **作者**：**@Roadless**（本仓库维护者 / 实拍验证人，GitHub ID：`@Roadless`）
