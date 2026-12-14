# dist/web · LUMIX DC-S9 已过实拍模块激活器（纯前端 · 中英双语）

> 本目录是 `https://wlxz-v.github.io/lumix-s9-mod/` 与离线网页包的发布源。2026-12-15 起由旧 `dist_web/` 迁移至此；旧包仅留档 `archive/legacy/`。

## 运行期文件

- `index.html` —— 页面本体（HTML + 内联 CSS/JS，由 `_app.js` + `_body.html` + `_style.css` 经 `tools/webgen/_sync_inline.py` 重建）。
- `payload.js` —— **schema 11 / v1.8.0** 载荷（deflate-raw + base64；由 `tools/webgen/_emit_payload.py` 从 `已过实拍/*/*.json` 生成）。
- `native_serial.js` —— 安卓 USB 串口桥接脚本，桌面浏览器检测不到 `window.NativeUsb` 时直接跳过；随网页一起发布，避免运行时 404。

`_app.js`、`_body.html`、`_style.css`、本 README 是源分片/说明；GitHub Pages 工作流只发布运行期文件。

## 功能

- 首页右上角 **ENGLISH / 中文** 一键切换整页语言（标题、分组、模块名称与描述、按钮、提示、日志全部切换）；选择保存在 `localStorage.s9_lang`，刷新后保持。默认中文。
- 已过实拍模块按两类展示：**功能激活 Feature activation（11）** 与 **视频制式 Video formats（14）**，共 25 个可执行条目，1601 条写入操作。
- 每个模块可展开查看完整写入计划（地址、位宽、值）；安装前由 `rangeOk()` 对每条目标做 EEPROM 禁区/可写窗口检查，写入后整段回读比对。
- `S14_raw14bit_photo` 已实测确认，不标「效果自观」；五个 `still_*` 与两个 `bt_flash_*` 静态补丁标注「效果自观」。`bt_flash_gatt` 为运行期动态 BLE GATT 热补丁，没有静态计划，见 `已过实拍/bt_flash/README.md`。
- 保留旧版成熟传输栈：Windows/macOS/Linux Chrome、Edge 用 WebSerial/WebUSB；安卓 Chrome 无 WebSerial 时自动退到 USB CDC-ACM。纯前端、无后端、无 CDN、发布后离线可用。

## 怎么打开

**必须走 http(s) 或 localhost，不能 file://**（浏览器在 `file://` 禁用 WebUSB/WebSerial）。

| 平台 | 入口 |
| --- | --- |
| 在线 | <https://wlxz-v.github.io/lumix-s9-mod/> |
| Windows | 根目录 `启动网页激活器.bat`（或 `bash 启动网页激活器.sh`） |
| macOS | 根目录 `启动网页激活器.command`（`chmod +x` 后双击） |
| Linux | 根目录 `启动网页激活器-linux.sh` |
| 安卓 Termux | `sh 启动网页激活器.sh` 后 Chrome 打开 `http://127.0.0.1:8731/` |

手动等价：仓库根目录 `python3 -m http.server 8731 --bind 127.0.0.1 -d dist/web`（或本目录内 `python3 -m http.server 8731 --bind 127.0.0.1`）。

## 使用步骤

1. 用 Chromium 浏览器打开页面（首页右上角可点 ENGLISH 切整页英文）。
2. **连接相机**：Windows/macOS/Linux 先 WebUSB 探测并切换到服务模式串口（RAM 选择子；不保存 EEPROM），再点连接串口；安卓直接走 WebUSB CDC-ACM。页面核验 `DC-S9` + `0210`。
3. **选择模块**：在「功能激活」或「视频制式」中展开 `<details>` 核对计划，点安装并确认。逐条下发后等待约 0.3 秒并整段回读校验。
4. **按需触发**：`S1_nr0_full` 切一次 Photo Style；`prores_menu_ram` 切一次录制格式或 PAL/NTSC；视频档位按对应归档 README 切一次机内菜单/画质。视频一次只装一档，换档前恢复原厂或关机取电池 5 秒。
5. **复原**：所有写入仅 RAM；关机取下电池 5–10 秒即回原厂。异常中断亦同。

## 构建、测试与不要改的文件

```bash
python -X utf8 tools/webgen/_emit_payload.py    # 归档 JSON → payload.js
python -X utf8 tools/webgen/_sync_inline.py     # 重建 index.html + dist/s9_web_bundle.zip
node tools/webgen/test_payload.js               # 离线：25 模块 / 1601 条写入计划 / 规则与特例
node tools/webgen/test_browser.js               # 无头 CDP：实际渲染、中英切换、25 个安装按钮与计划表
```

- 不手改 `payload.js` 或 `index.html`；改页面逻辑改 `_app.js` / `_body.html` / `_style.css` 后跑 `_sync_inline.py`；改模块数据改归档与生成器后重跑 `_emit_payload.py` 再内联。
- `test_browser.js` 需要本地 `http://127.0.0.1:8741/` 服务与 `--remote-debugging-port=9333` 的 Edge/Chrome（环境变量 `S9_URL` / `CDP_PORT` 可改）。它不连接任何相机或串口。
- 安卓壳资源由 `python android/sync_assets.py` 从 `dist/web/index.html` 与 `payload.js` 同步。
