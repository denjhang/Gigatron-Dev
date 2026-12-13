# 单 AY 播放器 · MmcM / Pator

在原版 128k7s8 上运行，`-map=128k`。PT3 直接嵌入模块，由目标机逐行解码。Pator 另有三首原生 PSG 寄存器日志，按帧无损压缩，不是由 PT3 转出的音频。曲目均内嵌，**不需要 SD 卡**，仓库不分发第三方音乐、镜像或录音。

## Pator · 六卷 24 首

[打开 Pator](http://127.0.0.1:8765/?gt1=pator.gt1&watch=1) · [打开 MmcM 首卷](http://127.0.0.1:8765/?gt1=pt3.gt1&watch=1)。`python -I scripts/build.py pator` 从 `PATOR_ROOT` 或已配置 MmcM 曲库的同级 `pator` 读取；也可明确传 `--library X:/path/to/pator`。服务未启动时运行 `python -I emulator/runjs/serve.py pator.gt1`。

《She Stole My Cat》固定在第一卷第一首，其余优先装入新作。前三卷各放一首原生 PSG（Detrimentum、Kizuna、Solitude），另外 21 首为单 AY PT3。没有从 PSG 猜测原始乐器和音符：`ay_extra.py` 压缩寄存器写入，保留重复触发、空帧和时序，`ay_extra.c` 在目标机逐帧还原并复用同一个混音器。未收双 AY、MTC 或尚无对应回放器的 BTP 工程（包括 Atarized）。

| 分卷 | GT1 字节 | 曲目（按播放顺序） |
|---|---:|---|
| [pator.gt1](http://127.0.0.1:8765/?gt1=pator.gt1&watch=1) | 63,269 | She Stole My Cat、Detrimentum、Vertigo |
| [pator-02.gt1](http://127.0.0.1:8765/?gt1=pator-02.gt1&watch=1) | 61,370 | Kizuna、Not Picking Up、Parallel Visions、Spectrumizer |
| [pator-03.gt1](http://127.0.0.1:8765/?gt1=pator-03.gt1&watch=1) | 61,897 | Solitude、Digital Espresso、Add Astra (act 2, act 3) |
| [pator-04.gt1](http://127.0.0.1:8765/?gt1=pator-04.gt1&watch=1) | 61,936 | Ascendant、Mizerna Cicha、Galaktika、Add Astra (prologue)、Whispers、Reko7、August Melancholy |
| [pator-05.gt1](http://127.0.0.1:8765/?gt1=pator-05.gt1&watch=1) | 58,176 | ODULA、Lost Memories、Dalthonizm - part 3、Smutek、Dalthonizm - part 2 |
| [pator-06.gt1](http://127.0.0.1:8765/?gt1=pator-06.gt1&watch=1) | 39,035 | Sick At Heart、It's Raining Outside |

用网页左侧「GT1 程序库」按文件名或曲名找卷。点击切换 GT1，从该卷第一首播放；不需要重载整个页面。下表及链接使用服务默认端口 8765，若使用 `--port` 则以终端显示的地址为准。

## 运行与操作

在项目根目录，用已恢复的 GLCC 2.6.37 编译。`--library` 指向**年份目录的父目录**。也可设 `PT3_ROOT`，或在 `.local/pt3-library.txt` 写一行本机目录；均未设置时使用 `.local/mmcm`。

```sh
python -I scripts/build.py pt3 --library 'X:/path/to/mmcm'
python -I emulator/runjs/serve.py pt3.gt1
```

若开发服务已启动，直接打开对应链接。浏览器限制声音时先点击画面。也能拖入原版 128k7s8 桌面模拟器。**左右**切上一首、下一首（卷内回绕），**Start / PageUp** 短按暂停或继续，**A / Delete** 手动切换 Buzz 1× / 2×，启动默认 2×，切歌保留选择，不改变普通方波音高。**↑↓** 移动列表青色游标，**B / Insert / Home** 确认播放；金色三角独立标记实际播放曲目。每首按自己的循环位置续播，不是自动跳曲。

默认用**模式 1**（每四行显示三行）。单独短按 **Select / PageDown**，由原 ROM 按 `1 → 2 → 3 → 0 → 1` 切换，换曲不重设显示模式。模式 2、3 的计算余量更大；模式 0 无黑线，但只能在垂直消隐中解码和写声道，不能实时播放本曲库。

### MmcM · 四卷 27 首

| 分卷 | GT1 字节 | 曲目（按播放顺序） |
|---|---:|---|
| [pt3.gt1](http://127.0.0.1:8765/?gt1=pt3.gt1&watch=1) | 53,393 | Fret、di-stream nom-nom、Dizzy desertv4 mod remmcmix、To Go Crazy、2016 mmcm rmx-dizzy-loadingamiga mod final spd 7644、DiHalt Fragment^19、Pull The Rubber、VeRvE...、Memories、Dizzy theme one remmcmix、Summer of Rain |
| [pt3-02.gt1](http://127.0.0.1:8765/?gt1=pt3-02.gt1&watch=1) | 61,491 | 2015 mmcm rmx dizzy crystal kingdoom title、DeLiVeR、Winter Vacation、I Think You Sync Autumn、CAFe ReAlT!me、H4nd5Up |
| [pt3-03.gt1](http://127.0.0.1:8765/?gt1=pt3-03.gt1&watch=1) | 59,960 | Warm days、MF Music Realtime...、d!-fr4gmEnt re4Lt!me、Fragment dh-2018、Time Wake Up、MF18 Realtime MuSic...、Dizzy seasidev4 mod remmcmix |
| [pt3-04.gt1](http://127.0.0.1:8765/?gt1=pt3-04.gt1&watch=1) | 31,612 | Dizzy crystalv8 mod remmcmix、Not Yet Time、Nice Place(Realtime) |

本次选择 `2017/`、`2018/`、`2019/` 下的 26 首，加 `2000/` 下单独指定的 Fret。**仓库不附音乐文件**。本机生成的 GT1 和录音也含第三方作品，勿未经许可分发。

## 128K 和绘制预算

- 参考 `lb3361/gigatron-lcc` 的 `gigatron/map128k/map.py` 和 `libcon1/map128k_asm.s`。启动时上半区从载入银行复制到 bank 2，像素在 bank 1，vCPU 地址仍是 16 位。必须从 `videoTable[0]` 取起始页（本机 2.6.37 为 `$82`，上游 `bc2964f` 为 `$88`）。`video.s` 的切页代码固定在低 32K；临时选 bank 1 时不访问 C 栈或高窗数据，写完恢复原控制位。像素和波形不共用内存。
- 参考 OLED 的三通道行与四行曲单。标题按长度用双宽双高、双高或双行，作者、时长和状态使用 3×5 小字。七八度键盘取**已提交**的实际相位增量，不是预读的下一音；超出 C1–B7 按八度折回。白键整键着色，黑键上下各保留一行黑边，中间 2×4 像素着色。由键底色渐变到通道色，增益分档起点为白键 0、1、12、40，黑键 0、1、12、60，64 色量化后相邻档可能同色。音量条显示程序输出增益而非实测声压。
- 全屏背景只画一次。`pt_refresh` 在每拍解码后按扫描线余量轮转检查 0–3 路，每路最多一次。模式 1 计入垂直消隐的额外计算时间，模式 2/3 按可见区的双倍以上执行机会缩短预留。`pt_lane` 批量取上次的相位步长、键位、力度和配色；键位和亮度都不变时不重画琴键，音量只填变化的差额。列表条目缓存于 bank 1 不可见的列，滚动时轮换 32 行的行表，分四次复制新行的 36×5 区域；移动游标不重置音乐时钟。网页 VGA 在 16 物理行的带内记录脏矩形，静止帧不上传。声音启用后以音频设备时钟推动仿真，挂起时 GT1 仍能无声运行。

### 钢琴区刷新实测（2026-12-13）

`node tests/pt3-replay.mjs --gt1 build/pator-02.gt1 --song 4 --mode 1 --frames 900 --visual --summary`。按每次 VSYNC 比较键盘和音量条区域（逻辑行 26–77），不计标题和曲单。`changeFps` 是每秒有像素变化的帧数，不是 VGA 约 60 Hz 的扫描频率；`checksPerLaneHz` 是三路平均每秒检查次数，长音无需每次重画。新布局在绘制结束后还检查显存中的键色和电平条。

| 曲目 | 变化帧/秒，原版 → 多路 | 每路检查/秒，原版 → 多路 |
|---|---:|---:|
| She Stole My Cat | 20.39 → 35.66 | 7.06 → 16.91 |
| Spectrumizer | 21.33 → 34.66 | 12.31 → 30.66 |
| Solitude | 29.86 → 40.32 | 14.24 → 38.85 |
| Fret | 24.66 → 40.72 | 8.13 → 19.24 |

以上均为前 900 帧、未滚动曲单的定周期对照。两版每首都是 751 拍，同曲四声道寄存器摘要一致。猫曲仍有 4 个间隔偏离 20 ms 超过 1 ms，其他三首在该窗口均为零；不能据此推断整曲都无抖动。

## 为什么直接读 PT3 比反推音符可靠

1. [独立诊断器](../../tools/pt3/inspect_pt3.py) 先校验模块边界、乐器步长和循环。位置表从 201 开始，位置值已是 Pattern 编号的三倍；取表指针后加 `位置值×2` 就是 A、B、C 三个小端地址。`B1 n` 表示下次读本列要等 n 行，**等待时乐器仍要逐 tick 推进**。A 列到期且下一个字节为 0 才换 Pattern，不能假定每段都恰好 64 行。
2. [player.c](player.c) 管理位置、行速和特效；[pt3.s](pt3.s) 的 `pt_cell` 在目标机读原始事件。`50–AF` 通常是 0–95 的音符索引；`C0` 休止，`D0` 只结束本格。`01/02/03/04/05/08/09` 的参数放在格末，按命令的逆序读取，分别是周期滑动、滑向目标音、Sample 起点、Ornament 起点、开关门、包络周期滑动、变速。超出乐器长度的起点回到循环点，避免误读下一个对象。`02` 后面的音符是**目的地**，不能当作直接跳到的新音。PT3.6 起保留进入滑音前的偏移。`09` 对当前行生效。
3. Sample 是乐器指令序列，不是 PCM。每步四字节，包括门控、音量与滑动、噪声/包络共用偏移、音调周期偏移。Ornament 是另一条独立循环的有符号半音序列。`pt_instrument` 合并音符与装饰，查对应的 ASM / REAL 表，解码 Sample 的有符号周期偏移和累积位。先合并周期偏移再转频率，不把这些偏移当音分。GLCC 的 `DEEK` 在页尾不会自动给高字节进位，**原始 PT3 指针和特效参数逐字节取；四字节 Sample 步用可跨页的 `COPYN` 读到寄存器**。选曲时一次解析 Sample 和 Ornament 指针表。
4. 三声部算完再合并共享包络周期：基准 + 当前 `08` 累计 + 各声部的有效乐器偏移。PT3 包络命令给的是大端周期，和文件里的地址字节序相反。下一 tick 才推进滑动。`pt_commit` 将预先打包的四路 `wavA、wavX、keyL、keyH` 一次调用写入，不重置振荡器相位。

### 例子：Fret 开头

`F0 02 BD 00 5D B1 04 6A` 选装饰 0、Sample 1，设 `C` 形、周期 93，列间隔 4 行，音符编号 26。ASM 表[26] 是 745。第一步禁止包络，方波约 148.77 Hz，带噪声；第二步音调和噪声都关，普通音量为 0，但包络启用，GT 默认输出 **74.39 Hz 锯齿**（手动切 1× 为 37.19 Hz）。只翻译 `6A` 或按音量 0 停音，低音都会丢。`di-stream nom-nom` 在 B 声部使用 `E` 和 `C`，同时频繁用 `09` 切 6、4、3 的行速。

## Buzz 的音高和音色

沿用用户提供的 `j2me_dev` 中 `vgm-browser-single/.../Ay2Midi.java` 的音乐判定，不运行 VGM 转换器。时钟取 1,773,400 Hz，`P=max(1,有效包络周期)`。

| 条件 | GT 处理 |
|---|---|
| 普通音 | 方波，频率 `clock/(16×tonePeriod)`，前三路一一对应 |
| 形状 8/C | 低档基频 `clock/(512×P)` |
| 形状 A/E | 低档基频 `clock/(1024×P)`，同一周期比上行低一八度 |
| 包络生效且上述低档基频 ≥20 Hz | 用锯齿直接发声。即使打开方波门也不否决 Buzz；多个声部共用一个 Buzz，避免同音叠加。高档只把该音高翻倍，对照 libzxtune 的波形重复频率 |
| 12–20 Hz 以下的过渡区、慢包络 | 前者近似固定电平，低于 12 Hz 的按 tick 取音量；不模拟高速 AM |
| 一次性包络 | 间隔 1–2 tick 的连续重触发按触发间隔近似，否则按形状上升或衰减，结束后归零 |
| 噪声 | 第四路用 GT 噪声波表，取最响的噪声门，音色不等同于 AY 的移位寄存器 |

这里不复刻 AY 混合门的相位扫描和非线性输出。低档不先截断到整数 Hz，也不生成 MIDI 音名；频率直接量化为 GT 的 7+8 位相位增量。超过 3,906.25 Hz 的频率向下折八度。普通长周期 ≥1024 每四个周期取一个中点，节省 RAM。与低档相同，2× 档也按硬件上限折返。

## 性能、容量和边界

- `SYS_SetMode(1)` 保留每组前三条物理扫描线，第四条留给 vCPU。每行 200 个原生时钟，6.25 MHz 下 **625 行 = 20 ms = 一帧加 104 行**。旧版只在帧边界发声，平均 50 Hz 但相邻 tick 常在 16.7/33.3 ms 间跳动。现在按绝对期限推进，行号到 521 向帧计数进位，`pt_wait` 用 `frameCount` 的有符号模差和 `videoY` 等待；晚到不多等一帧。消隐奇数行从 `$B3` 开始，可见偶数行按 `40 + 2 × videoY` 估计，末组与 vCPU 时间片会带来少量误差。只适用于原版 128k7s8 默认行表时序，不能与重排 `frameCount` 的 MIDI 中断混用。
- 本行最后一拍混音完，先读下行 A 列；如果 A 在等待，就顺带读 B。写完最后一拍才公布回跳并读剩余列。包络重触发按**实际生效的拍号**计时，`09` 仍作用于新行第一拍。行内的轻拍才画一个电平条的变化部分。慢包络直接用 `RDIVU` 同时取得步数和余数。
- `pt_commit` 对四路各执行一次 `COPYN(4)`，不动相位。模式 1 在消隐期写入明显快于可见区，`pt_wait` 在消隐期补偿 14 行。持续落后超过两帧时限制积压，防止落后 128 帧后把过期时间误认成未来，造成两秒以上停顿。暂停、换曲后重新定时。
- [pack.py](pack.py) 将频率表拆为 48 字一组，每组再建三个 16 字入口，以移位和掩码代替每次除以 48。纯 PT3 卷的曲目预算为 43,500 字节，带一首压缩 PSG 的卷为 44,200 字节，实际仍受链接时两个连续内存区与代码布局限制。MmcM 首卷固定前两首后按大小挑选，首卷 34,833 字节模块，11 首。列表每曲用 10 行显存尾部，所以每卷上限 11 首。换曲库后卷号和大小可能变化。
- 只验证单 AY、2 号 ASM / 3 号 REAL 表、连续列和完整乐器的 PT3.5–3.7 / Vortex Tracker II 1.0 模块。特效仅 `01/02/03/04/05/08/09`，每格至多四个。非本子集、双芯片和截断输入由打包器拒绝，不能把本例当作任意 PT3 播放器。
- 参考：libzxtune `protracker3_compiled.cpp`、`vortex_base.cpp`、`aym_base_track.cpp`，RoboPlay `players/src/pt3.c`、`pt3.h`，以及 `j2me_dev/docs/TONERT_HANDOFF.md` 第 8 节。上述项目不是构建依赖。

### 四种显示模式实测（2026-12-13）

以下表格为加入键盘及 128K 映射之前的历史基线。

同一份 Fret，选曲后 900 次 VSYNC（15.0048 秒），旧版为 `20874fd`。测的是原版 128k7s8 模拟器的目标机时间，不是浏览器帧率。表中间隔是两次提交之间的时间，不等于解码耗时。

| 模式 | 每组四线 | 旧 → 新 tick 数 | `advance` 中位数，旧 → 新 (ms) | 新版间隔范围 (ms) |
|---|---|---:|---:|---:|
| 0 | `ABCD` | 85 → 255 | 83.779 → 50.011 | 34.244–83.141 |
| 1 | `ABC-` | 511 → 751 | 21.283 → 12.056 | 19.109–20.811 |
| 2 | `A-C-` | 751 → 751 | 11.811 → 6.980 | 19.652–20.380 |
| 3 | `A---` | 751 → 751 | 8.323 → 4.800 | 19.796–20.140 |

- 模式 1 的 Fret 同窗口解码峰值从 40.003 降到 17.956 ms；相邻提交偏离 20 ms 超过 1 ms 的次数由 492 降至 0。不要把这段结果外推为全部曲目零抖动：同窗口 di-stream 有 2 次、首卷第 5 首有 4 次。三首各 751 拍的四路 `registerHash` 均与旧版模式 3 一致。
- 模式 1 跑五卷 27 首到首次回跳，177,587 tick 的总数、三路音高摘要和 Buzz 计数均吻合。各曲均速 49.994–50.017 Hz，间隔 13.32–24.48 ms，解码峰值 22.44 ms。177,560 个曲内间隔里有 882 个（0.497%）偏离 20 ms 超过 1 ms。`pt3-albums.py` 要求**每首**这类间隔不超过 `tick 数 // 1000` 且最大间隔小于 25 ms；本档只有 **5/27** 通过，脚本返回非零。换段及多列同时更新仍可能晚到，随后按原期限追回。
- 模式 2 用相同五卷和严格门槛 **27/27 通过**，间隔 19.60–20.40 ms，偏差超过 1 ms 的次数为零，解码峰值 12.68 ms。优先画面选模式 1，优先节拍稳定选模式 2。
- 模式 0 不能靠调整等待循环追到 50 Hz。每 521 行中仅约 41 行垂直消隐有 vCPU 时间，连写寄存器都只能集中在这些时隙。新版完整 Fret 首遍用 11,217 帧，旧版模式 3 用 3,685 帧；两者 3,072 拍的四路寄存器摘要完全相同，**是减速，不是跳过乐器步**。

## 怎样复核

```sh
python -I tools/pt3/inspect_pt3.py 'X:/path/to/mmcm'
python -I tools/pt3/test_inspect_pt3.py 'X:/path/to/mmcm' -v
node tests/pt3-replay.mjs --loop --controls --dump build/fret
node tests/pt3-replay.mjs --song 2 --loop --dump build/di-stream
node tests/pt3-replay.mjs --low --frames 900 --dump build/fret-low
node tests/pt3-replay.mjs --scroll --frames 900 --controls --summary
node tests/pt3-replay.mjs --gt1 build/pator-02.gt1 --song 4 --mode 1 --rapid --loop --summary
python -I tests/pt3-albums.py 'X:/path/to/pator' --pator --mode 2 --jobs 3
for mode in 0 1 2 3; do node tests/pt3-replay.mjs --mode "$mode" --frames 900 --summary; done
python -I tests/pt3-albums.py 'X:/path/to/mmcm' --jobs 4
python -I tests/pt3-albums.py 'X:/path/to/mmcm' --jobs 4 --mode 2
```

不加 `--mode` 测程序实际启动模式。指定模式时，测试在选曲完成的 VSYNC 边界将 RAM `$0A..0C` 设为原 ROM 对应的 B/C/D 行处理入口，逐帧检查，既不改 ROM 也不改 GT1。`--scroll` 以 30 帧为周期模拟上下滚动；`--controls` 验证暂停、切歌、浏览、确认、手动八度、Select 四档回转。`--summary` 的 `registerHash` 覆盖每拍四路的波形、增益、相位步长，不含自由运行的相位；比较摘要时要确保 `initialTicks` 和 `count` 都一致。

`--rapid` 在正式计时前交替左右切歌，使用 6–30 帧的七种按键间隔，不等待每首就绪。逐次核对曲号，每组回到原曲后比较标题区像素，最后再中断一次切歌回到原曲。去掉 `--rapid` 用相同参数对照整曲 `registerHash`。切换期间播放器先静音，在列表、字形和每批 12 列标题之间继续读取左右键，不逐首排队试听。模式 1 从 Parallel Visions 切到 Spectrumizer 到第一拍实测约 404 ms，不含网页缓冲。

时间报告以原生 CPU 周期换算毫秒：`gapMs` 在连续两次四路寄存器写完后用 `ticks` 低字节写入作标记，`outside1ms` 统计偏离 20 ms 超过 1 ms 的间隔数。`decodeMs` 从 `advance` 入口到首次回到 `main`，包括 ROM 在此间输出视频的时间，不包括等拍和显示更新。`--build` 可给 `pt3-albums.py` 指定另一份 GT1 与映射所在目录，方便同曲对照。短窗口 `tick 数 / 时间` 受首尾截断影响，不宜只看平均值。

无需 Python 音频依赖，目标机回放使用项目 JS 核心和 Node 24。`--dump` 导出每条扫描线的 OUTX 锁存值（`outx.wav`，31,250 Hz PCM8）、前 120 帧和末帧的 RGB222 逻辑像素。`--loop` 到第一次回跳为止。全卷测试逐首按键切换、检查首遍 tick 数、非静音、速度、Buzz tick 数，比较三路 GT 相位步长的 SHA-256；这能查出音高与节奏偏差，不等于和真实 AY 的模拟波形逐样本相等。
