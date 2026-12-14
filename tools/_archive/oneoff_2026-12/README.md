# tools/_archive/oneoff_2026-12 —— 一次性探针/补丁/分析脚本归档

2026-12-15 从 `tools/` 根目录归拢的 **116 个** 下划线前缀脚本（约 1 MB），仅作历史留档。

保留在 `tools/` 根目录的活跃生成器白名单：`_422_tables.py`、`_gen_422_tables.py`、`_gen_bt_flash.py`、`_gen_still_stages.py`、`_sync_still_manifest.py`；以及 38 个正式工具（见 `tools/README.md`）。

## 来源与性质

- `_probe_*` / `_photo_probe_live*` / `_photo_diag*` / `_dump*` / `_pxstat*` / `_show*` / `_add*` / `_write_doc*` / `_review*` 等均为开发期一次性探针、取数、补丁或文档草稿，正式结论已进入 `tools/` 正式工具、`docs/`、`data/` 与 `已过实拍/`。
- 部分脚本假设从仓库根目录运行且硬编码旧路径（如 `tools/_xxx.py` 的自身位置或历史目录名），仅作参考，**不保证可直接运行**；与正式工具同名逻辑以 `tools/` 为准。
- 其中许多是历史 patch 类脚本，**禁止重跑**（参照 `tools/_archive/patches/README.md` 的警告），避免在已修文件上二次修改。
- 该目录在 `tools/` 内，不会被任何正式工具或网页生成器 import。
