# 日常仿真：H5 + Neutralino.js

Windows 下双击根目录 `simulate.cmd`，再把 `build/Block-Shooter.gt1` 或 `build/music-chord.gt1` 拖入窗口。它定位到原版发布目录并启动 EXE，不要求 npm 或 Electron。需要系统 **Microsoft Edge WebView2 Runtime**。本次只核验包体、资源和本机运行时文件，尚未实测窗口、按键或音频。原页面有 CDN 依赖。

## 三类目录不要混用

| 入口 | 用途 |
|---|---|
| `.local/neutralino-20251201/` | 原 `runjs/dist/gigatron-128k/` 的 Windows 发布包。EXE 与 `resources.neu` 必须同目录；不进 Git。|
| `emulator/runjs/` | 可编辑的 H5 前端和 Neutralino 配置。`python -I emulator/runjs/assemble.py` 生成 `build/emulator/`，不改变上面的原包。运行方法见 [ROM 与模拟器恢复](../docs/hardware/rom128k7.md)。|
| `tools/tracker/` | 独立 Windows 音源试听器，读 `.gbas.c`，不运行 GT1。|

原包指纹（2025-12-01 12:36，旧工程根目录 `runjs` 版本）：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `gigatron-128k-win_x64.exe` | 2623488 | `3fc5860df90720bd69564b168b4c5bf91a93de26eaa3a921d5ad294d6c9ffa58` |
| `resources.neu` | 38035702 | `d092296a5753c690301bd292c35415ebc79655429694c74a07559fb8027b755a` |

`resources.neu` 里逐字节找到了 `128k7s8`。包体大头是 SD 镜像，不是 Chromium。旧 `gigatron-rom-master-7e50019/Utils/runjs` 的 12:49 包用相同 EXE、不同资源，`main.js` 还会自动挂载 `./sd.vhd`。不确定当年使用的是哪一份，勿将这两个资源包混记为同一构建。

## 早期 Electron 试验

`zip/gigatron-128k-runjs-混乱/` 和 `zip/gigatron-128k-runjs6/electron-main.js` 证明曾尝试 Electron；后一份用 `BrowserWindow` 加载 `html/index_128k.html`。但保留下来的后期轻量版是 Neutralino.js 6.3.0（`.neu` + 系统 WebView）。`@electron/asar` 也可作为打包工具依赖，不能仅凭它判断运行时。旧实验只做索引，不将其依赖树放入主线。
