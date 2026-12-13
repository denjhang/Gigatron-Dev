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

## 左侧 GT1 程序库

用 `serve.py` 启动或重启开发服务后，左栏列出 `build/` 顶层的 GT1。按 Pator、MmcM 和其他程序分组。可搜索文件名、作者分组和卷内曲名；Enter 加载首个匹配的 **GT1 文件**，Esc 退出搜索。切换文件复用模拟器和音量设置，重启当前项只需再点一次。曲名匹配帮助定位分卷，不会在模拟器内自动跳曲。右上角刷新按钮只更新目录；新编译的播放器把曲名索引写在指纹匹配的 `.gt1.map.json` 里。缺失映射不影响按文件名加载。没有本地目录接口时不显示侧栏，保留原拖放功能。

视频按 16 个物理行分带，合并边界相同的相邻脏区，静止画面继续统计刷新但不上传整帧。音频启用后由设备时钟驱动，采样率跟随输出设备。PT3 / Pator 播放页使用较大缓冲，以小批次追赶短暂的调度延迟。它会增加一些听感延迟，遇到数秒的主线程停顿仍可能欠载。监视器中的「最长间隔」是两次仿真调度观察到的音频时钟最大间隔，并不是曲谱 tick 长度。

## 运行监视器

运行 `python -I scripts/build.py game` 或 `harbor` 后，GT1 旁会生成 `.gt1.map.json`。开发服务直接读取，**不要求改 ROM 或给 GT1 插桩**。文件按 GLCC 的 `--fragments` 建立，地址范围左闭右开。GT1 与映射文件 SHA-256 不匹配时，不标注函数名；缺文件也可运行。原桌面发布包不包含这个面板。

- **青色 VGA 刷新 / 秒**按模拟器实际 VSYNC 计数，**橙色画面变化 / 秒**比较相邻 VGA 帧全部 480 条扫描线，每组四个重复的水平像素取一个。全屏静止时，刷新仍继续，变化应接近 0。闪烁一个像素也算变化，不能等同于游戏主循环或浏览器最终呈现帧率。仿真速度 = 实际执行原生周期 ÷（墙钟用时 × 6,250,000）。趋势保留最近 60 个采样窗口，正常约 30 秒，后台节流会影响数值。
- **热点路径**仅在核验出项目 `128k7s8` ROM 后开启。原生 PC 即将执行 `$0307` 时，取 `Y:X` 作为本次 vCPU 操作码地址。按模块名和函数名归并非连续 CODE 片段。无匹配代码的取指、换入其他银行的取指，按物理地址显示。百分比是取指频次，不是 CPU 用时；包含等待和 SYS 重试。跨区转移包含调用、返回、分支和中断，同区连续取指不计。最多记录 16,384 种转移，达到上限时显示提示。
- **内存分布**按逻辑地址从左至右每行 32 页，每页 256 B。点页查看覆盖它的片段完整范围。混合页主色依次优先代码、数据、BSS、其余加载字节，红线标记默认显存区。载入量按不重复 GT1 目标字节计算，不含文件头；链接片段可能另有填充或运行时初始化。空白不等于可用 RAM，不能用它推算堆栈余量。高窗和物理取指按四个 32 KiB 银行显示。
- **四声道**显示四组频率字 `keyW`、衰减 `wavA`、波形 `wavX`、全局 `soundTimer` 与 vIRQ 向量。只读快照可能错过短打击音，持续性验证用下面的回放。网页缓冲是已排队音频尾端领先 Web Audio 时钟的估计值；欠载记录尾端落后而重新排队的次数，丢弃记录队列满时跳过的输出样本。两项从页面启动累计，刷新重置，不是声卡硬件计数。若听到拖慢，先看仿真速度和这两项是否同步变化，再用定周期回放排查 GT1。

进入稳定场景后点「清零热点」排除启动解压，做一组相同操作，再「暂停采样」和「导出 JSON」。暂停采样或收起面板只停止取指统计，不暂停模拟器；重新载入程序会清空上次统计。导出包括程序与 ROM 指纹、加载区间、链接片段、趋势、热点和转移，不包含 ROM、RAM 或曲库内容。

### 无浏览器回归（本机 Node 24）

```sh
node --test tests/*.test.mjs
node tests/harbor-replay.mjs
node tests/harbor-replay.mjs --full --dump build/harbor-full
```

普通回放 600 次刷新，完整回放 2,304 次（24 小节），之后两者都会测试方向、暂停与音乐开关。`--dump` 在指定目录生成 `frames.raw`（160×120，每像素一字节 `00BBGGRR`，取首条有效扫描线）和 `outx.wav`（每条物理扫描线采一次，31,250 Hz 单声道 PCM8）。完整回放保留全部逻辑帧，帧率 `31250/521`；普通回放每三帧存一张，帧率 `31250/1563`。输出目录只用于生成物。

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

## 旧音乐引擎曲库

在项目根目录运行 `python -I emulator/runjs/import_music.py "X:/旧工程/bin/music"`，再刷新程序库。脚本从 music_gt1 目录和同级的 music_128k.gt1 复制到本地 build，文件名中的空格改成短横线。遇到同名同内容会跳过，同名不同内容会停止。

搜索“旧引擎”“巴赫”“Bach”、BWV 编号或原文件名。按文件名归类，版本和波形变体分开列出，文件数不等于曲目数。
