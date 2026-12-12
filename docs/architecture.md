# 运行边界与数据流

初读建议先做[同一份汇编、两种内存布局的实验](hardware/glcc-from-c.md)，再看[128K7 与 ROMvX0 的图形分工和旧实验复盘](graphics/128k7-vs-vx0.md)。

```text
PC: MIDI + midi_config.ini → midi_converter → GBAS music_data
    → gbas_to_c.py → .gbas.c ┬→ Tracker（PC 音源仿真）
                             └→ GLCC + music.c + sound.s + clock.s → music-*.gt1
游戏: main.c + game.ovl → GLCC → Block-Shooter.gt1
仿真: GT1 → H5 CPU/视频/音频 + 128k7s8 ROM → Neutralino / WebView2
```

- `tools/` 是开发机程序；`sdk/audio/` 是目标机驱动。GLCC `.s` 是 Python 形式的汇编生成脚本，不是原生 x86 或 GNU 汇编。不要混用早期直出 C 的工具和后期驱动。
- `-rom=dev7` 选择 vCPU / ABI，`-map=64k` 是链接布局，`128k7s8` 是实际模拟器 ROM。三者不是同一开关。128K 板的显存分银行不意味着程序能直接寻址连续 128 KiB。
- 游戏主程序与音乐播放器目前各自链接。游戏通过 `frameCount` 等帧，短音效用全局 `soundTimer`。vIRQ 音乐也使用二者，见[资源冲突](audio/sound-engine.md)。
- 合成由 ROM 扫描线程序完成，四路混合约 7812.5 Hz；模拟器输出采样率不等于芯片原始采样率。8 位是混音输出宽度，不是每个声道各 8 位。
- `build/` 是可重新生成的输出；`.local/` 放原包、参考产物和本地输入，不作开发源。`toolchain/` 只存本机编译环境。`scripts/local-inputs.tsv` 每行是 SHA-256、迁入位置、旧根相对路径。
