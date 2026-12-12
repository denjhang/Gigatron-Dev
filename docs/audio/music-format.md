# MIDI 到播放器的曲目格式

播放器不读标准 MIDI，也不执行 GBAS。旧 `bin/mid2glcc_gtmid/` 的 C++ 转换器对应 `tools/midi-converter/`；第二步使用旧 `bin/music/gbas_to_c.py` 对应的 `tools/music-compiler/gbas_to_c.py`，不要换成转换器目录里的早期同名脚本。

假设已编译的 `midi_converter` 在 PATH 中，在项目根目录可分两步转换：

```sh
midi_converter piece.mid piece.gbas -d -np -config tools/midi-converter/midi_config.ini
python tools/music-compiler/gbas_to_c.py piece.gbas
```

`-d` 动态分配最多四路，`-np` 关闭细弯音输出。脚本在**当前目录**写出 `piece.gbas.c`，用文件主名 `piece` 作为 C 符号，故应使用合法标识符。建议直接使用 `python scripts/build.py music --song piece.mid`。脚本在临时目录中同步模板的 `extern`、`midis[]` 和数据文件，链接后保留 `build/music_data_c/` 供 Tracker 试听。默认测试曲为 `chord.gbas`。只编译可信来源的 C 数据。

## 数据如何解释

`music_data` 中的 `call eatSound_Timer,t` 是绝对帧号，脚本从 0 开始求差，正差拆成每项最多 126 帧的 `D`。`call beep,c,n,vol,w,bend` 的 `vol=0` 生成 `X`，否则生成 `W`，其中 `v=clamp(127-vol,64,127)` 是直接写入 `wavA` 的值。转换器把音符限制在 12–105；声道 `c` 为 1–4，波形 `w` 通常为 0–3。

| 宏 | 字节（十六进制操作码） | 行为 |
| --- | --- | --- |
| `D(x)` | `01`–`7F` | 延时 x 帧，约 60 帧/秒 |
| `X(c)` | `80`–`83` | 将该路频率清零 |
| `W(c,n,v,w)` | `B0`–`B3`，再跟 `n,v,w` | 写 `wavA`、`wavX`，查 ROM 音符表设置频率 |

例如 `W(1,60,64,3),D(30),X(1),0` 在声道 1 播放约半秒后关音并结束本段。连续的 `W` 之间没有延时，表示同一时刻更新多路。每个 `nohop` 数据段最多 250 字节，含段尾 `0`，不会拆开命令。命令位置的 `0` 让 `_midi.p` 换到 `_midi.q` 指向的下一段，指针表末尾的空指针才结束整曲。参数中的 `0` 不是结束符。

## 可选 WV 事件（潮汐港）

[《晚潮来信》](../../examples/tide-harbor/score.c) 在 GLCC 中用 `#pragma glcc option("MIDI_WV")` 启用 CPU 7 的可选解码路径；没有该选项时仍生成原驱动。`WV(c,n,v,w,cents)` 是[乐谱生成器](../../examples/tide-harbor/ornaments.py)的构建期接口，不是 Tracker 或通用 GBAS 的新语法。它将音高按 `round(32768 × 440 × 2^((n-69+cents/100)/12) / 7812.5)` 量化为相位步长 `k`，发出五字节 `B4–B7, wavA, wavX, k & 127, k >> 7`，低两位选择声道。驱动直接写入该声道 `FA–FD`，不清振荡器相位。单条 WV 是一次绝对音高设定；连续搭配延时才能得到颤音和滑音。旧版播放器不能读这种新曲目。

## 旧格式与排错

- 生成头仍定义 `N`（`90`–`93` 加音符）和 `M`（`A0`–`A3` 加音符、音量）。当前驱动的两次参数判断相同，`N` 和 `M` 都只取音符，`M` 的音量会被当作下一条命令。新数据只用 `D/X/W`。
- 脚本按包含原中文注释的 `proc music_data '先定时，再演奏，一次性演奏4个通道` 定位，遇 `endproc` 停止；不执行 `tick_sum`、`sound off` 或 `goto`。找不到入口可能只生成空指针表。`beep` 五项只匹配无符号十进制，负弯音会让整行漏掉，正弯音的第五项也不编码。
- C++ 输出中单独的 Note Off 分支为空，不能保证每次停音都有 `X`。遇到拖音先查 GBAS 是否有零音量 `beep`，再查生成数据。旧脚本头注释的 `memsize` 只累计末段，不能用作总占用。

参见[乐器宏](instrument-macros.md)和[播放时钟](sound-engine.md)。
