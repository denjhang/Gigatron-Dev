# MmcM · PT3 直解播放器

这是运行在 Gigatron 上的 **PT3 子集播放器**。GT1 内装的是原始 `.pt3` 模块，另带固定的音表、分频表、曲名和程序。目标机逐行读音符、逐 tick 推进乐器，直接写 GT 声道。不经过 VGM、MIDI、AY 寄存器流或预渲染音频。没有修改 ROM、Tracker 或潮汐港。

## 运行与操作

在项目根目录，用已恢复的 GLCC 2.6.37 编译。`--library` 指向**年份目录的父目录**。也可设 `PT3_ROOT`，或在 `.local/pt3-library.txt` 写一行本机目录；均未设置时使用 `.local/mmcm`。

```sh
python -I scripts/build.py pt3 --library 'X:/path/to/mmcm'
python -I emulator/runjs/serve.py pt3.gt1
```

若开发服务已启动，直接打开对应链接。浏览器限制声音时先点击画面。也能拖入原版 128k7s8 桌面模拟器。**左右**切上一首、下一首（卷内回绕），**Start / PageUp** 短按暂停或继续，**A / Delete** 切换 Buzz 低、高八度，不改变普通方波音高。每首按自己的循环位置续播，不是自动跳曲。

| 分卷 | 顺序（本次本地曲库） |
|---|---|
| [01 · 10 首](http://127.0.0.1:8765/?gt1=pt3.gt1&watch=1) | **Fret**、**di-stream nom-nom**、Dizzy desertv4、To Go Crazy、2016 mmcm rmx-dizzy-loadingamiga、DiHalt Fragment^19、Pull The Rubber、VeRvE...、Memories、Dizzy theme one |
| [02 · 4 首](http://127.0.0.1:8765/?gt1=pt3-02.gt1) | 2015 mmcm rmx dizzy crystal kingdoom title、DeLiVeR、Winter Vacation、I Think You Sync Autumn |
| [03 · 5 首](http://127.0.0.1:8765/?gt1=pt3-03.gt1) | CAFe ReAlT!me、H4nd5Up、Warm days、MF Music Realtime...、Nice Place |
| [04 · 5 首](http://127.0.0.1:8765/?gt1=pt3-04.gt1) | d!-fr4gmEnt re4Lt!me、Fragment dh-2018、Time Wake Up、MF18 Realtime MuSic...、Dizzy seasidev4 |
| [05 · 3 首](http://127.0.0.1:8765/?gt1=pt3-05.gt1) | Dizzy crystalv8、Not Yet Time、Summer of Rain |

本次选择 `2017/`、`2018/`、`2019/` 下的 26 首，加 `2000/` 下单独指定的 Fret。**仓库不附音乐文件**。本机生成的 GT1 和录音也含第三方作品，勿未经许可分发。

## 为什么直接读 PT3 比反推音符可靠

1. [独立诊断器](../../tools/pt3/inspect_pt3.py) 先校验模块边界、乐器步长和循环。位置表从 201 开始，位置值已是 Pattern 编号的三倍；取表指针后加 `位置值×2` 就是 A、B、C 三个小端地址。`B1 n` 表示下次读本列要等 n 行，**等待时乐器仍要逐 tick 推进**。A 列到期且下一个字节为 0 才换 Pattern，不能假定每段都恰好 64 行。
2. [player.c](player.c) 在目标机读事件。`50–AF` 通常是 0–95 的音符索引；`C0` 休止，`D0` 只结束本格。`01/02/08/09` 的参数放在格末，按命令的逆序读取，分别是周期滑动、滑向目标音、包络周期滑动、变速。`02` 后面的音符是**目的地**，不能当作直接跳到的新音。PT3.6 起保留进入滑音前的偏移。`09` 对当前行生效。
3. Sample 是乐器指令序列，不是 PCM。每步四字节，包括门控、音量与滑动、噪声/包络共用偏移、音调周期偏移。Ornament 是另一条独立循环的有符号半音序列。[pt3.s](pt3.s) 的 `pt_pitch` 合并音符与装饰，查 ASM 表，解码 Sample 的有符号周期偏移和累积位。先合并周期偏移再转频率，不把这些偏移当音分。GLCC 的 `DEEK` 在页尾不会自动给高字节进位，**读原始 PT3 指针、特效和 Sample 的非对齐字时必须逐字节取**。
4. 三声部算完再合并共享包络周期：基准 + 当前 `08` 累计 + 各声部的有效乐器偏移。PT3 包络命令给的是大端周期，和文件里的地址字节序相反。下一 tick 才推进滑动。`pt_commit` 将预先打包的四路 `wavA、wavX、keyL、keyH` 一次调用写入，不重置振荡器相位。

### 例子：Fret 开头

`F0 02 BD 00 5D B1 04 6A` 选装饰 0、Sample 1，设 `C` 形、周期 93，列间隔 4 行，音符编号 26。ASM 表[26] 是 745。第一步禁止包络，方波约 148.77 Hz，带噪声；第二步音调和噪声都关，普通音量为 0，但包络启用，GT 输出 **37.19 Hz 锯齿**。只翻译 `6A` 或按音量 0 停音，低音都会丢。`di-stream nom-nom` 在 B 声部使用 `E` 和 `C`，同时频繁用 `09` 切 6、4、3 的行速。

## Buzz 的音高和音色

沿用用户提供的 `j2me_dev` 中 `vgm-browser-single/.../Ay2Midi.java` 的音乐判定，不运行 VGM 转换器。时钟取 1,773,400 Hz，`P=max(1,有效包络周期)`。

| 条件 | GT 处理 |
|---|---|
| 普通音 | 方波，频率 `clock/(16×tonePeriod)`，前三路一一对应 |
| 形状 8/C | 低档基频 `clock/(512×P)` |
| 形状 A/E | 低档基频 `clock/(1024×P)`，同一周期比上行低一八度 |
| 包络生效且上述低档基频 ≥20 Hz | 用锯齿直接发声。即使打开方波门也不否决 Buzz；多个声部共用一个 Buzz，避免同音叠加。高档只把该音高翻倍，对照 libzxtune 的波形重复频率 |
| 12–20 Hz 以下的过渡区、慢包络 | 前者近似固定电平，低于 12 Hz 的按 tick 取音量；不模拟高速 AM |
| 一次性包络 | 所选曲使用形状 1；短于等于 2 tick 的连续重触发按触发间隔近似，否则按衰减处理 |
| 噪声 | 第四路用 GT 噪声波表，取最响的噪声门，音色不等同于 AY 的移位寄存器 |

这里不复刻 AY 混合门的相位扫描和非线性输出。低档不先截断到整数 Hz，也不生成 MIDI 音名；频率直接量化为 GT 的 7+8 位相位增量。超过 3,906.25 Hz 的频率向下折八度。普通长周期 ≥1024 每四个周期取一个中点，节省 RAM。与低档相同，2× 档也按硬件上限折返。

## 性能、容量和边界

- `SYS_SetMode(3)` 把更多扫描线让给 vCPU，实际 VGA 画面有扫描线。每行 200 个原生时钟，6.25 MHz 下 **625 行 = 20 ms = 一帧加 104 行**。旧版只在帧边界发声，平均 50 Hz 但相邻 tick 常在 16.7/33.3 ms 间跳动。现在按绝对期限推进，行号到 521 向帧计数进位，`pt_wait` 用 `frameCount` 的有符号模差和 `videoY` 等待；晚到不多等一帧。消隐奇数行从 `$B3` 开始，可见偶数行按 `40 + 2 × videoY` 估计，末组与 vCPU 时间片会带来少量误差。只适用于原版 128k7s8 默认行表时序，不能与重排 `frameCount` 的 MIDI 中断混用。
- 四声道打包后等待，再集中提交；`pt_wait` 取指占比大表示在等下一拍，不能据此判定解码超时。慢包络按折返相位一次计算，不再逐级循环。非读行 tick 只重绘一条电平条发生变化的区域。暂停、切歌及切换八度重新设定下一拍的期限，避免界面绘制后连续补播。
- [pack.py](pack.py) 将频率表拆为 48 字一组，每组恰好一行显存尾部的 96 字节；每组再建三个 16 字入口，以移位和掩码代替每次除以 48。画面只写前 160 列。每卷给完整模块保留 31,000 字节预算。两首先选，再按原始大小装入尽量多的曲目；首卷原始模块 30,962 字节，10 首；其他卷大件优先。换曲库后卷号和大小可能变化。
- 只验证单 AY、2 号 ASM 表、连续列和完整乐器的 PT3.5–3.7 / Vortex Tracker II 1.0 模块。特效仅 `01/02/08/09`，每格至多四个。非本子集、双芯片和截断输入由打包器拒绝，不能把本例当作任意 PT3 播放器。
- 参考：libzxtune `protracker3_compiled.cpp`、`vortex_base.cpp`、`aym_base_track.cpp`，RoboPlay `players/src/pt3.c`、`pt3.h`，以及 `j2me_dev/docs/TONERT_HANDOFF.md` 第 8 节。上述项目不是构建依赖。

## 怎样复核

```sh
python -I tools/pt3/inspect_pt3.py 'X:/path/to/mmcm'
python -I tools/pt3/test_inspect_pt3.py 'X:/path/to/mmcm' -v
node tests/pt3-replay.mjs --loop --controls --dump build/fret
node tests/pt3-replay.mjs --song 2 --loop --dump build/di-stream
node tests/pt3-replay.mjs --high --frames 900 --dump build/fret-high
python -I tests/pt3-albums.py 'X:/path/to/mmcm' --jobs 4
```

时间报告以原生 CPU 周期换算毫秒：`gapMs` 在连续两次四路寄存器写完后用 `ticks` 低字节写入作标记，`outside1ms` 统计偏离 20 ms 超过 1 ms 的间隔数。`decodeMs` 从 `advance` 入口到首次回到 `main`，包括 ROM 在此间输出视频的时间，不包括等拍和显示更新。`--build` 可给 `pt3-albums.py` 指定另一份 GT1 与映射所在目录，方便同曲对照。短窗口 `tick 数 / 时间` 受首尾截断影响，不宜只看平均值。

无需 Python 音频依赖，目标机回放使用项目 JS 核心和 Node 24。`--dump` 导出每条扫描线的 OUTX 锁存值（`outx.wav`，31,250 Hz PCM8）、前 120 帧和末帧的 RGB222 逻辑像素。`--loop` 到第一次回跳为止。全卷测试逐首按键切换、检查首遍 tick 数、非静音、速度、Buzz tick 数，比较三路 GT 相位步长的 SHA-256；这能查出音高与节奏偏差，不等于和真实 AY 的模拟波形逐样本相等。
