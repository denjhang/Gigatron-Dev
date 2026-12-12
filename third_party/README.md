# 第三方来源和范围

- `midifile`：原 `bin/mid2glcc_gtmid/midifile-master` 的 `include/`、`src/`、[LICENSE.txt](midifile/LICENSE.txt)，从源码编译，不依赖原静态库。
- `imgui`：Tracker 随附的 `imgui-master-20251217`，保留原 `imconfig.h`、核心、SDL2/OpenGL3 后端和 FreeType 支持，见 [LICENSE.txt](imgui/LICENSE.txt)。不含字体和示例项目。
- `glcc`：原 `gigatron-lcc-master-2025.12.3` 的 [GLCC](glcc/CPYRIGHT.glcc) 与 [LCC](glcc/CPYRIGHT.lcc) 说明。`sdk/audio` 与播放器基于 GLCC 的实现，`clock.s` 沿用原版。工具链仅在本机恢复。
- [模拟器许可](../emulator/runjs/LICENSE) 和 [ROM 许可](../rom/LICENSE) 分别随源文件或配方保留。SDL2、FreeType、WebView2、Neutralino 运行时为本机依赖。外部快照目录名不充当未经核实的上游提交号。

本工程未给所有历史代码统一重新授权。整套曲库、第三方可执行文件、图标、原包、SD、私人记录及参考资料不随源码库分发。对外发布前需另行确认对应代码和资源的授权。
