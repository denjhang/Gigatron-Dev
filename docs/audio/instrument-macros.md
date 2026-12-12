# 乐器宏：哪些设置会生效

乐器宏在电脑上展开成 `beep` 事件，Gigatron 不读取 INI。旧 `bin/mid2glcc_gtmid/` 的 `ini_parser.cpp` 负责解析，`midi_converter.cpp` 决定实际输出；新位置为 `tools/midi-converter/`。旧 `bin/music/` 也有一份内容不同的配置，复现时应显式传入 `-config tools/midi-converter/midi_config.ini`。

```ini
[General]
default_accuracy=30

[Instrument_0]
name=Piano
accuracy=10
vol=63 50 36 24
note=0
wave=3 1
pitch_bend=0
```

`Instrument_0` 按从 0 开始的 MIDI Program 编号匹配，不是硬件声道。字段区分大小写，序列用空格分隔。加载配置后，只有换算时长大于 0 帧的起音才展开宏。

- **步长**：按 `round(60 / accuracy)` 帧更新，最少 1 帧。示例每 6 帧一步。用正数；`-accuracy` 和 `-vl` 共用同一参数，会覆盖乐器精度，也影响普通事件的音量量化。
- **`vol`**：数值限制到 0–63，按音量序列长度生成步骤，遇原音符结束则截断。宏音量直接使用，不再按力度缩放或做最低音量抬升。`wave` 较短时沿用末项，较长不会增加步数；示例依次使用 `3,1,1,1`。`-ch1wave` 至 `-ch4wave` 可覆盖波形。
- **`note` / `pitch_bend`**：`note` 只取首项作半音偏移。弯音按音分换算，整半音部分可能已折进音符；剩余细弯音不进入 [C 曲目格式](music-format.md)。
- **鼓声**：原 MIDI 第 10 通道（索引 9）、音符 27–87 走 `[Drum_音符号]`，如 `[Drum_36]`。只取精度和首个波形，起音音量固定 63，释放为 0，不按普通乐器展开完整包络。

## 已知限制

解析器认识 `loop_start`、`loop_end`、`>=10 40`、`35~45=10`、`=5`，但转换器的序列提取只取普通数值，不执行循环、渐变或保持。要重复一个值，请直接写多次。

旧配置中的 `relase` 是拼写错误，会被跳过，后续数值仍算起音。即便改成 `release`，解析器也只是把后半段放入同一个宏的 `release_elements`，而转换器查找的是 `release_vol`、`release_wave`、`release_pitch_bend` 类型，解析器又不接受这些独立键。因此普通乐器实际回退到释放音量 `30 20 10 0`、起音波形序列和零弯音。调音时应核对生成的 `beep` 和 `W/X`，不要仅凭 INI 判断效果。
