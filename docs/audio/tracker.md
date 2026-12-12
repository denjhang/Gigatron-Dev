# Gigatron Tracker：独立音源试听器

Windows 上从根目录运行 `python scripts/build.py music`，再双击 `tools/tracker/run.cmd`。脚本把当前目录设到 `build/`，使播放器能找到 `music_data_c/` 和正确的 UCRT64 动态库。不是双击 GT1。构建命令见[构建指南](../build-guide.md)。

- `main.cpp` 解析 `.gbas.c` 分段数据；GUI 提供文件选择、播放/停止、0.1–4 倍速和寄存器查看。命令行支持 `-c`、`-speed`、`-bit 4/8`。默认仿真位深与 8 位 ROM 不一定相同。
- `gigatron_emu.c` 仿真四声道，`winmm.c` 输出。它没有执行 Gigatron ROM 或游戏，也没有完整的 Pattern/乐器编辑器。
- 2025-12 的版本 1–3 从 ImGui 窗口逐步调整字体与 DPI；版本 4 的存档名记录切曲卡死，不表示已修复。2026-03-31 版本 5 将 `D` 累加为绝对帧号，`build_event_timeline()` 先展开寄存器写入，`advance_timeline()` 处理全部到期事件，避免同帧音符数量改变逻辑时间。四月的日志是运行痕迹，不是新版本。
- `legacy/tracker-1` 到 `legacy/tracker-5` 只恢复压缩包内的 `main.cpp`，可用 `git diff legacy/tracker-4 legacy/tracker-5 -- tools/tracker/main.cpp`。`legacy/tracker-source` 才包括配套源码。迁入后 ImGui 改为共享源码路径，应用仅直接用 OpenGL 1.1，扩展加载交给 ImGui OpenGL3 后端；不再要求 GLEW。

**待检验**：音高表仅有 96 项，最后一项为零，当前代码按音符号直接查表，不能把 MIDI 95–105 当成已通过的音区。先用仓库和弦样例，暂不使用含超范围高音的曲目。后续需核对高音、密集和弦的速度、换曲、窗口 DPI 和音量映射。迁移只验证了编译链接，没有做 GUI 与听感验收。
