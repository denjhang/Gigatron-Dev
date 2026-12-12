# 声音引擎与帧时钟

在项目根目录运行 `python scripts/build.py music` 构建播放器。旧 `bin/music/` 中的 `sound.s`、`clock.s` 对应 `sdk/audio/` 下的同名文件，`music.c` 对应 `examples/music-player/music.c`。这两个 `.s` 是 GLCC 的汇编生成脚本；不要混用旧 `bin/mid2glcc_gtmid/` 中的同名驱动。

## 播放路径

- 示例先 `sound_reset(1)`，再把曲目的**分段指针表**交给 `midi_play()`。它先清空四路频率，启动时等待首次中断取到数据，之后由 vIRQ 继续播放。传 `0` 停止；`midi_playing()` 非零表示仍在播放。`midi_chain()` 只在当前曲目已进入最后一段时接受续曲，不是任意长度的队列。
- `clock.s` 安装 `_vIrqHandler`，调用 `sound.s` 的 `_vIrqAltHandler`。后者连续处理到期事件，遇到延时便安排下一次中断。需要支持 vIRQ 的 ROM（v5a 起）；旧目标的占位实现不能播放。示例按 dev7 编写，采样缓冲位于 `0x8000` 和 `0x8080`，不要假设 32 KB 机器可用。
- 原始模板引用 `bwv883f1701`。新脚本默认循环仓库自带的四声道和弦 `chord`，显示曲名、时间、四路 `wavX` 和混合输出采样。多曲时上/左选上一曲，下/右选下一曲，数字从 1 开始选曲；只有一曲时切换无可见效果。

## 为什么游戏不能直接叠加背景音乐

| 共享资源 | 当前行为与冲突 |
| --- | --- |
| 声道 1–4 | `sound_on(c, Hz, 音量, 波形)` 直接改写该路；音乐的 `W` 也写同一组寄存器。游戏所有短音效用声道 1，后写者覆盖前者。`sound_reset()` 和 `sound_all_off()` 会影响全部四路。 |
| 全局 `soundTimer` | 游戏每次音效调用 `sound_set_timer(1)`，并非只给声道 1 计时。音乐中断把它刷新为 255，曲终清零。并用会截断音乐，或令短音持续过久。 |
| `frameCount` | 播放器启动写入 `0xFF`，中断还会重排计数。游戏等待 `frameCount == nextFrame`，目标值可能被跳过，导致卡顿。游戏自己的 `frame_counter` 不能解除这层等待。 |

目前两个构建目标独立。若要合并，需同时为音效留出声道、由一个调度器管理全局计时并单独关掉到期声道、用 `_wait(1)` 或 `_clock()` 差值替代精确等值等待。`_wait` 观察 `videoY`，`_clock` 用 `_vIrqTicks` 补偿重排。只把音效改到声道 4 不够。

参见[曲目格式](music-format.md)和[游戏操作](../../games/block-shooter/README.md)。
