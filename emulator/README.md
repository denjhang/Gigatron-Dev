# 日常仿真：H5 + Neutralino.js

Windows 下双击根目录 `simulate.cmd`，再把 `build/Block-Shooter.gt1` 或 `build/music-chord.gt1` 拖入窗口。它定位到原版发布目录并启动 EXE，不要求 npm 或 Electron。需要系统 **Microsoft Edge WebView2 Runtime**。本次只核验包体、资源和本机运行时文件，尚未实测窗口、按键或音频。原页面有 CDN 依赖。

## 网页开发版：自动装入 GT1 和监听重编

在仓库根目录执行，示例用[潮汐港](../examples/tide-harbor/README.md)：

```sh
python -I scripts/build.py harbor
python -I emulator/runjs/serve.py tide-harbor.gt1
```

首次使用若没有 `build/emulator/resources/gigatron.rom`，先按[构建与恢复](../docs/build-guide.md)准备本地资源并运行 `python -I emulator/runjs/assemble.py --web-only`。已有资源不必重组，重组会覆盖开发版的 SD 镜像。服务直接读取 `emulator/runjs/resources` 下的前端源码，以及已准备的 ROM、SD 和 `build/` 顶层的 GT1。页面仍使用原来的 CDN 依赖。

- [潮汐港，监听重编](http://127.0.0.1:8765/?gt1=tide-harbor.gt1&watch=1)：首次载入 ROM 和程序，随后约每秒检查一次目标文件的修改时间和大小。另开终端重新编译成功后，仅重启 GT1，标题 `#1` 变为 `#2`。重载不保留运行中的进度；后台标签页可能被浏览器限速。
- [方块射击，只加载一次](http://127.0.0.1:8765/?gt1=Block-Shooter.gt1) · [和弦播放器](http://127.0.0.1:8765/?gt1=music-chord.gt1) · [原始启动页](http://127.0.0.1:8765/)。`gt1` 只填文件名，用英文字母、数字、下划线、点和短横线，首字符为字母、数字或下划线。不是外部网址或磁盘路径。
- 带 `gt1` 的链接无需点击即可启动视频；浏览器若阻止声音，点击页面启用。仍可选择文件或拖放，手动加载 GT1 / ROM 后停止监听。重新打开带 `watch=1` 的链接恢复监听。
- 服务只监听 `127.0.0.1`，端口可用 `--port` 选择，Ctrl+C 结束。不修改原版桌面包。用 Python 启动服务后，打开打印出的链接即可，无需安装 npm 包。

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
