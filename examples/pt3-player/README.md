# 单 AY 播放器 · MmcM / Pator

在原版 128k7s8 上运行，`-map=128k`。PT3 直接嵌入模块，由目标机逐行解码。Pator 另有三首原生 PSG 寄存器日志，按帧无损压缩，不是由 PT3 转出的音频。曲目均内嵌，**不需要 SD 卡**，仓库不分发第三方音乐、镜像或录音。

## Pator · 六卷 24 首

[打开 Pator](http://127.0.0.1:8765/?gt1=pator.gt1&watch=1) · [打开 MmcM 首卷](http://127.0.0.1:8765/?gt1=pt3.gt1&watch=1)。`python -I scripts/build.py pator` 从 `PATOR_ROOT` 或已配置 MmcM 曲库的同级 `pator` 读取；也可明确传 `--library X:/path/to/pator`。服务未启动时运行 `python -I emulator/runjs/serve.py pator.gt1`。

《She Stole My Cat》固定在第一卷第一首，其余优先装入新作。前三卷各放一首原生 PSG（Detrimentum、Kizuna、Solitude），另外 21 首为单 AY PT3。没有从 PSG 猜测原始乐器和音符：`ay_extra.py` 压缩寄存器写入，保留重复触发、空帧和时序，`ay_extra.c` 在目标机逐帧还原并复用同一个混音器。未收双 AY、MTC 或尚无对应回放器的 BTP 工程（包括 Atarized）。

| 分卷 | GT1 字节 | 曲目（按播放顺序） |
|---|---:|---|
| [pator.gt1](http://127.0.0.1:8765/?gt1=pator.gt1&watch=1) | 63,212 | She Stole My Cat、Detrimentum、Vertigo |
| [pator-02.gt1](http://127.0.0.1:8765/?gt1=pator-02.gt1&watch=1) | 63,230 | Kizuna、Not Picking Up、Parallel Visions、Spectrumizer |
| [pator-03.gt1](http://127.0.0.1:8765/?gt1=pator-03.gt1&watch=1) | 63,340 | Solitude、Digital Espresso、Add Astra (act 2, act 3) |
| [pator-04.gt1](http://127.0.0.1:8765/?gt1=pator-04.gt1&watch=1) | 63,802 | Ascendant、Mizerna Cicha、Galaktika、Add Astra (prologue)、Whispers、Reko7、August Melancholy |
| [pator-05.gt1](http://127.0.0.1:8765/?gt1=pator-05.gt1&watch=1) | 60,768 | ODULA、Lost Memories、Dalthonizm - part 3、Smutek、Dalthonizm - part 2 |
| [pator-06.gt1](http://127.0.0.1:8765/?gt1=pator-06.gt1&watch=1) | 41,823 | Sick At Heart、It's Raining Outside |

用网页左侧「GT1 程序库」按文件名或曲名找卷。点击切换 GT1，从该卷第一首播放；不需要重载整个页面。下表及链接使用服务默认端口 8765，若使用 `--port` 则以终端显示的地址为准。

## 运行与操作

在项目根目录，用已恢复的 GLCC 2.6.37 编译。`--library` 指向**年份目录的父目录**。也可设 `PT3_ROOT`，或在 `.local/pt3-library.txt` 写一行本机目录；均未设置时使用 `.local/mmcm`。

```sh
python -I scripts/build.py pt3 --library 'X:/path/to/mmcm'
python -I emulator/runjs/serve.py pt3.gt1
```

若开发服务已启动，直接打开对应链接。浏览器限制声音时先点击画面。也能拖入原版 128k7s8 桌面模拟器。

- 短按 **Start / PageUp** 在播放列表和设置之间切换。单独持续按住约两秒会触发 ROM 软复位。两边独立记住滚动位置和青色游标，金色三角标记正在播放的曲目。
- **↑↓** 浏览。播放列表中，**A / Delete / Backspace / End** 播放选中曲目，选中当前曲目会从头播放。**←→** 直接切歌，卷内回绕。
- **B / Insert / Home** 随时暂停或继续，浏览其他曲目和进入设置时也一样。PLAY 右侧显示进度和当前时间 / 总时间。暂停显示 HOLD，时间冻结。总时长按首次播放到曲尾计算，重复段从模块自带的循环点续播，时钟也跳回对应位置。
- 设置页四行滚动。普通构建有十二项。PT_SMALL_KEYS 紧凑构建保留 BUZZ、OCT、两个混音增益、REPEAT、MODE 和 PLAY RATE。除 NEXTSID 外，**A 或 →** 调到下一档，**←** 调到上一档。增益到达上下限时停在端点。调整立即生效，换行、按 **Start** 返回列表、卷内切歌都会保留设置。重新加载 GT1 后恢复默认。

| 菜单 | 默认值 | 作用 |
|---|---|---|
| TONE1 WAVE | SQUARE | A 红。选择原方波、SAW 锯齿、TRI 三角 |
| TONE2 WAVE | SQUARE | B 黄。选项同上，独立保存 |
| TONE3 WAVE | SQUARE | C 绿。选项同上，独立保存 |
| NEXTSID | `OFF <A>` | **A** 开关，**←→** 选 A、B 或 C。在 WAVETABLE 模式下将这一路的纯方波改为 Creep 风格的变脉宽方波 |
| BUZZ | WAVETABLE | 动态波表、锯齿、wavA、wavX、两者同时扫描 |
| OCT | AUTO | 包络倍频可选 1X、2X、AUTO |
| NOISE GAIN | 125% | 共享噪音混合后调节，0% 到 200%，每档 25% |
| HIHAT GAIN | 100% | 在原有高音补偿后调节周期小于 40 的方波，0% 到 400%，每档 25%。相同音区的方波音效也会受影响 |
| REPEAT | 1X | 顺序模式下首遍结束就切歌。选 2X 时再播放一遍循环段，再切歌 |
| MODE | ORDER | ORDER 在卷内顺序播放，末曲接第一首。LOOP ONE 持续重复当前曲的循环段，忽略 REPEAT，仍可手动切歌。单曲卷两种模式均直接衔接原曲循环点 |
| SID GAIN | 150% | 调节改波后的声音。范围 0–400%，每档 25%。100% 保留原增益，0% 静音改波音色 |
| PLAY RATE | 50HZ | 在首行按 **↑** 到最后一项，用 **A** 或 **←→** 切换 50HZ 和 60HZ。立即改变每秒解码拍数，音高表不变。进度和时长按原曲 50 拍一秒显示。 |

**《Day of Victory》曲目预设**　完整播放器识别 NQ 的原始 PT3 后，首次进入本曲时采用 60HZ、A SAW、B SQUARE、C SAW、NEXTSID ON B。单曲版与 NQ 2016 第四卷第 2 首使用相同的设置。可用 Start 继续调整。循环沿用当前值，切出本曲会恢复卷内其他曲目的速率、三路音色和 PWM 选择，切回会恢复本曲的修改。重新加载 GT1 恢复出厂预设。增益等其他设置仍在卷内共享。

其他曲目初始为 50HZ，三路 SQUARE，NEXTSID OFF。按 **Start** 打开首屏，前三行分别决定 A、B、C 的音色。**A** 或 **→** 前进，**←** 后退。第四行 NEXTSID 用 **A** 切换 PWM，**←→** 指定其目标通道。其余选项向下滚动，或在第一行按两次 **↑** 到 SID GAIN。关闭并重开菜单会回到这四行，保留选择的音色和增益。

当某路 WAVE 为 SQUARE，单独开 PWM 得到变脉宽方波。选了波形再开 PWM 时，脉宽控制该曲线的通过宽度。移走或关闭 PWM 即可听到该通道的完整曲线。开关只作用于音色，卷内切歌保留设置。

每个启用的通道将 `MODE:` 换成 `M:` 和对应简图。A 红、B 黄、C 绿。简图在 10×5 像素内用六种状态表示 33 档脉宽，零宽显示彩色低电平。暂停、休止、增益静音或旁路时显示灰色参考波。单独关闭某一路的两个效果后，该行恢复 `MODE:`。

WAVETABLE 模式下，音色替换作用于普通纯方波。包络、噪声鼓和音高步进达到 6912 的高音保留原处理。NEXTSID 只调制选中的一路。播放器按每拍实际发声的组合分配波表，其他通道可以继续使用 SAW 或 TRI。普通的三路同波共用一张表。需要四种波形且第四振荡器正在补滑音时，可暂借空闲噪声槽，在下一拍需要噪声之前还原原机的随机排列。配对包络、单次包络和非 WT 合成仍有优先权。

普通构建和四个 `listen-native-*` 试听文件均以模式 2 启动。除上述预设外，默认三路 SQUARE，NEXTSID 关闭。Select 由 ROM 切换显示模式，播放期间不会自动降亮度。密集段混用多种波形和 PWM 仍可能拖拍，尤其是模式 1。参见[三档固定显示模式实测](../../docs/audio/ay-performance.md#native-perf-20261216)。

《Solitude》建议在 1:12 选择 B，1:28 选择 C。A 在这段使用包络，保留原声。开启 PWM 时，普通锯齿包络可使用第 1 号波表，让第 3 号波表供另一通道调制。

用 `node tests/pt3-replay.mjs --gt1 build/listen-sid-creep.gt1 --sid B --sid-gain 150 --mode 2 --frames 3200 --visual --summary` 检查有源拍数 pulseTicks 和不同宽度数 pulseWidths。可将文件换成自己的普通构建。回放参数在测量前选通道，`--controls` 另用按键测试菜单。

增益 100% 沿用原有混音，三项都在 GT 的 63 级上限处限幅。NOISE GAIN 不调节借用第四路的包络音效。自动切歌时，已经打开的设置菜单保留在原来的选项上。

默认用**模式 2**（每四行显示两行），为波表合成留出时间。单独短按 **Select / PageDown**，由原 ROM 按 `1 → 2 → 3 → 0 → 1` 切换，换曲不重设显示模式。模式 2、3 的计算余量更大；模式 0 无黑线，但只能在垂直消隐中解码和写声道，不能实时播放本曲库。

### MmcM · 四卷 27 首

| 分卷 | GT1 字节 | 曲目（按播放顺序） |
|---|---:|---|
| [pt3.gt1](http://127.0.0.1:8765/?gt1=pt3.gt1&watch=1) | 55,987 | Fret、di-stream nom-nom、Dizzy desertv4 mod remmcmix、To Go Crazy、2016 mmcm rmx-dizzy-loadingamiga mod final spd 7644、DiHalt Fragment^19、Pull The Rubber、VeRvE...、Memories、Dizzy theme one remmcmix、Summer of Rain |
| [pt3-02.gt1](http://127.0.0.1:8765/?gt1=pt3-02.gt1&watch=1) | 64,083 | 2015 mmcm rmx dizzy crystal kingdoom title、DeLiVeR、Winter Vacation、I Think You Sync Autumn、CAFe ReAlT!me、H4nd5Up |
| [pt3-03.gt1](http://127.0.0.1:8765/?gt1=pt3-03.gt1&watch=1) | 62,553 | Warm days、MF Music Realtime...、d!-fr4gmEnt re4Lt!me、Fragment dh-2018、Time Wake Up、MF18 Realtime MuSic...、Dizzy seasidev4 mod remmcmix |
| [pt3-04.gt1](http://127.0.0.1:8765/?gt1=pt3-04.gt1&watch=1) | 34,211 | Dizzy crystalv8 mod remmcmix、Not Yet Time、Nice Place(Realtime) |

本次选择 `2017/`、`2018/`、`2019/` 下的 26 首，加 `2000/` 下单独指定的 Fret。**仓库不附音乐文件**。本机生成的 GT1 和录音也含第三方作品，勿未经许可分发。

## 128K 和绘制预算

- 参考 `lb3361/gigatron-lcc` 的 `gigatron/map128k/map.py` 和 `libcon1/map128k_asm.s`。启动时上半区从载入银行复制到 bank 2，像素在 bank 1，vCPU 地址仍是 16 位。必须从 `videoTable[0]` 取起始页（本机 2.6.37 为 `$82`，上游 `bc2964f` 为 `$88`）。`video.s` 的切页代码固定在低 32K；临时选 bank 1 时不访问 C 栈或高窗数据，写完恢复原控制位。像素和波形不共用内存。
- A/B/C 左侧红、黄、绿彩条显示声部电平。MODE 依次显示 T、N 和两位噪声周期、E。关闭的字母变灰。三行 N 和 PERIOD 共用最新的噪声、包络周期，按各自行的开关点亮或灰显。所有门关闭时仍跟踪寄存器，切歌清零。ENV WAV 在未使用包络的通道显示灰色共享轮廓。开门时先画紫色简图，正向锯齿的波表槽 1 会根据实际通断选择两段轮廓。随后按光栅余量从当前通道采八点更新，竖线表示跳变。PERIOD 用十进制显示滑动与乐器偏移后的 P，未用位显示灰零。三角形完整周期使用 2P。
- 音调键用声部色，包络键用紫色并随扫描改变亮度。T 和 E 从提交时的 AY 周期估计最近琴键，超出 C1–B7 按八度折回。单次包络按斜坡周期标记。N 用灰色，从右到左将 00–31 等距映射到 84 键。N 在白键上涂深灰，在黑键上涂浅灰并保留上下轮廓。同键优先级为 N、E、T，N 移开后恢复下层颜色。慢包络按当前电平着色，快速包络用峰值。
- 每拍提交时保存 AY 快照。N 和两位周期独立更新，开关或周期改变时直接复制缓存图块并更新灰键，T 和 E 另行调度，包络周期数字单独比较。包络数字最多连续推迟三拍，刷新时取最新值，短暂的中间值可能跳过。琴键另行分批绘制。不可见列分别缓存曲单和指示器图块。

### 钢琴区刷新实测（2026-12-13）

`node tests/pt3-replay.mjs --gt1 build/pator-02.gt1 --song 4 --mode 1 --frames 900 --visual --summary`。按每次 VSYNC 比较键盘和音量条区域（逻辑行 26–77），不计标题和曲单。`changeFps` 是每秒有像素变化的帧数，不是 VGA 约 60 Hz 的扫描频率；`checksPerLaneHz` 是三路平均每秒检查次数，长音无需每次重画。新版还检查电平条、门控字母、噪声键位、包络形状和两组数字。以下旧布局数据仅供参考。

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
4. 三声部算完再合并共享包络周期：基准 + 当前 `08` 累计 + 各声部的有效乐器偏移。PT3 包络命令给的是大端周期，和文件里的地址字节序相反。下一 tick 才推进滑动。`pt_commit` 将预先打包的四路 `wavA、wavX、keyL、keyH` 一次调用写入，非 SAW 周期包络重触发时重置对应振荡器。

### 例子：Fret 开头

`F0 02 BD 00 5D B1 04 6A` 选装饰 0、Sample 1，设 `C` 形、周期 93，列间隔 4 行，音符编号 26。ASM 表[26] 是 745。第一步禁止包络，方波约 148.77 Hz，带噪声；第二步音调和噪声都关，普通音量为 0，但包络启用，GT 默认输出 **74.39 Hz 非线性包络**（手动切 1× 为 37.19 Hz）。只翻译 `6A` 或按音量 0 停音，低音都会丢。`di-stream nom-nom` 在 B 声部使用 `E` 和 `C`，同时频繁用 `09` 切 6、4、3 的行速。

## Buzz 的音高和音色

### WT 实时合成

[听见，也看见 AY · GT 音视频优化专题](../../docs/audio/gt-ay-retrospective.md) · [包络门控与绘制调度实测](../../docs/audio/ay-performance.md)。PT3 仍以 50 Hz 解码。WT 每拍位移达到 3 格时，在解码和提交后分两次移动门控，目标约 100 Hz，保留带符号的相位余数。两次移动的时间间隔随负载变化。2:1 时同时更新相隔 32 点的另一组门。

[AY 差距与全曲库统计](../../docs/audio/ay-gap-audit.md)。非 SAW 的 AUTO 将周期振荡延伸到约 20 Hz。慢包络按 50 Hz 更新音调和噪声电平。WA、WX、AX 使用线性斜坡和相对拍频做扫描实验。回放测试可用 --buzz wt/saw/wa/wx/ax 任选一档。

GT 读取音调周期 T、共享包络周期 P、形状和门控位。构建时只生成通用曲线和查表常量。时钟为 1,773,400 Hz。AUTO 对 8/C 形使用完整周期 D=P，对 A/E 形使用 D=2P，基频为时钟除以 256D。重复触发的单次包络用实际触发频率近似。1×、2× 沿用旧档位，周期包络 AUTO 对应旧 2×，连续重触发 AUTO 对应旧 1×。

- 波形 3 存放非线性包络，8 形反向读取。波形 1 存放三角包络或方波门控后的复合音。SAW 恢复线性锯齿。普通方波、噪声保留在槽 2、0。
- 方波频率与包络频率之比为 16D/T。接近 1/N（N=1…8）时用一个振荡周期容纳 N 次包络；接近 2:1 时每周期放两个方波门。按周期误差估算每拍的相对相移，累计到一个格子时只更新 2 或 4 个边沿点。
- 初次建表或更换比例时，先切回普通包络，随后按扫描线余量每次生成 8 点，写完 64 点才使用新表。模式 1 重载段可能出现节拍偏差。
- 超出支持比例、音调周期小于 64、周期误差超过 24 或估算每拍需移动超过两格时，退回无方波门控的包络近似。快速多路包络仍只取第一路。保留 GT 噪声序列，共享噪声累加各路电平，和超过 32 的部分按四分之一计，最高 63，慢包络按 50 Hz 更新。没有保持所有 AY 振荡器的独立相位。

原版 128k7s8 下 WT + AUTO 模式 2，51 首各测开头 300 帧，共 12,750 拍。6,993 拍带快速 Buzz，其中 5,784 拍选用槽 1，4,878 拍使用动态方波门控。测试逐点核对槽 1 的波形和门位置，节拍间隔均在 20 ± 1 ms 内。未据此判断整曲或实机音色。

## 性能、容量和边界

- `SYS_SetMode(1)` 保留每组前三条物理扫描线，第四条留给 vCPU。每行 200 个原生时钟，6.25 MHz 下 **625 行 = 20 ms = 一帧加 104 行**。旧版只在帧边界发声，平均 50 Hz 但相邻 tick 常在 16.7/33.3 ms 间跳动。现在按绝对期限推进，行号到 521 向帧计数进位，`pt_wait` 用 `frameCount` 的有符号模差和 `videoY` 等待；晚到不多等一帧。消隐奇数行从 `$B3` 开始，可见偶数行按 `40 + 2 × videoY` 估计，末组与 vCPU 时间片会带来少量误差。只适用于原版 128k7s8 默认行表时序，不能与重排 `frameCount` 的 MIDI 中断混用。
- 本行最后一拍混音完，先读下行 A 列；如果 A 在等待，就顺带读 B。写完最后一拍才公布回跳并读剩余列。包络重触发按**实际生效的拍号**计时，`09` 仍作用于新行第一拍。慢包络直接用 `RDIVU` 同时取得步数和余数。
- `pt_commit` 对四路各执行一次 `COPYN(4)`。模式 1 在消隐期写入明显快于可见区，`pt_wait` 在消隐期补偿 14 行。持续落后超过两帧时限制积压，防止落后 128 帧后把过期时间误认成未来，造成两秒以上停顿。暂停、换曲后重新定时。60HZ 档每帧推进一拍，按 31,250 行每秒和每帧 521 行计算，标称约 59.98 Hz。播放速度约为默认值的 1.2 倍。负载过高时实际速率会下降。
- [pack.py](pack.py) 对 512 以下的音调周期和 Buzz 将频率表拆为 48 字一组，每组再建三个 16 字入口，以移位和掩码代替每次除以 48。较长音调周期只存步长低字节，由三个周期阈值还原高位。自动分卷的曲目预算为 37,000 字节，实际仍受链接时两个连续内存区与代码布局限制。MmcM 首卷固定前两首后按大小挑选，首卷 34,833 字节模块，11 首。列表每曲用 10 行显存尾部，所以每卷上限 11 首。换曲库后卷号和大小可能变化。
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
python -I tests/pt3-settings.py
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

不加 `--mode` 测程序实际启动模式。指定模式时，测试在选曲完成的 VSYNC 边界将 RAM `$0A..0C` 设为原 ROM 对应的 B/C/D 行处理入口，逐帧检查，既不改 ROM 也不改 GT1。`--scroll` 以 30 帧为周期模拟上下滚动；`--controls` 验证 Start 切换与列表像素恢复、B 暂停、切歌、浏览、A 确认、手动八度、Select 四档回转。`--summary` 的 `registerHash` 覆盖每拍四路的波形、增益、相位步长，不含自由运行的相位；比较摘要时要确保 `initialTicks` 和 `count` 都一致。

`--rapid` 在正式计时前交替左右切歌，使用 6–30 帧的七种按键间隔，不等待每首就绪。逐次核对曲号，每组回到原曲后比较标题区像素，最后再中断一次切歌回到原曲。去掉 `--rapid` 用相同参数对照整曲 `registerHash`。切换期间播放器先静音，在列表、字形和每批 12 列标题之间继续读取左右键，不逐首排队试听。模式 1 从 Parallel Visions 切到 Spectrumizer 到第一拍实测约 404 ms，不含网页缓冲。

时间报告以原生 CPU 周期换算毫秒：`gapMs` 在连续两次四路寄存器写完后用 `ticks` 低字节写入作标记，`outside1ms` 统计偏离 20 ms 超过 1 ms 的间隔数。`decodeMs` 从 `advance` 入口到首次回到 `main`，包括 ROM 在此间输出视频的时间，不包括等拍和显示更新。`--build` 可给 `pt3-albums.py` 指定另一份 GT1 与映射所在目录，方便同曲对照。短窗口 `tick 数 / 时间` 受首尾截断影响，不宜只看平均值。

无需 Python 音频依赖，目标机回放使用项目 JS 核心和 Node 24。`--dump` 导出每条扫描线的 OUTX 锁存值（`outx.wav`，31,250 Hz PCM8）、前 120 帧和末帧的 RGB222 逻辑像素。`--loop` 采集到第一遍曲尾，顺序模式会验证下一曲的编号和时钟。`tests/pt3-settings.py` 用两首合成短曲和 PSG 寄存器流检验循环点、模式切换、全部增益档位以及两套音高表。旧音高基准测试 pt3-albums.py 固定 SAW + 2×，逐首按键切换、检查首遍 tick 数、非静音、速度、Buzz tick 数，比较三路 GT 相位步长的 SHA-256；这能查出音高与节奏偏差，不等于和真实 AY 的模拟波形逐样本相等。

## MmcM 年份目录

运行 `python -X utf8 -I scripts/build.py mmcm`。使用与 pt3 相同的本地曲库配置或 --library 参数，按 1998 年起的四位年份目录逐年生成 mmcm-YYYY-NN.gt1。每卷最多 11 条，按旧版音量曲线和音高表分卷。原 pt3 四卷仍在跨年精选里。左侧可以展开年份、搜索曲名，点击载入对应卷，再用方向键和 B 选曲。

支持该库的 PT3、MT3、TS 和内嵌 Vortex 模块的 Spectrum CODE 文件。02TS 分成 AY1、AY2 两个独立条目，无法同时播放。年份构建允许列间未使用数据和乐器后的填充，仍检查流边界和乐器范围。

## 作者年份目录和混装

日常只重建 MmcM 和 Pator。其他作者由 `python -I scripts/catalog.py 作者名` 显式指定，按作者、年份选卷。PT3 在该年和目标卷中都超过半数时，优先把可容纳的 PT2、STC 和至多一个 PSG 合入 PT3 卷。纯 PT2 或 STC 分卷，PT2 与 STC 导入时保留乐器和乐句。指定单一种类构建只用于独立检查，改变分卷策略时不要沿用旧的 --resume 结果。自定义 PCM 实验与可执行 .ay 不走批量模块构建。

[分卷开销与格式调查](../../docs/audio/ay-performance.md)

### 已选作者补卷

运行 `python -I scripts/pt3_complete.py` 可以按现有本地 GT1 和曲目单补齐已选作者的 PT3 曲目。MmcM 从 1998 年开始，已有卷按作者、年份和曲名计数，补卷编号从 701 开始。双 AY 分轨独听。非标准文件头、损坏或缺失乐器的兼容记录见本地 `build/pt3-supplement.json`。补卷不会刷新已有的同名曲目。
