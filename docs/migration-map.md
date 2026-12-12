# 新旧文件对照

原目录只读保留。下表前缀 `bin/` 指原 `glcc-20251127-2.6.37/bin/`。日常只改新工程。完整本地输入位置见 [清单](../scripts/local-inputs.tsv)。

| 旧位置 | 新位置 | 选择理由 |
|---|---|---|
| `bin/2025.12.1/Block Shooter214.c` | `games/block-shooter/src/main.c` | 与 `blit_test214新版本.c` 相同，复现同名 GT1 |
| `bin/2025.12.1/blit_test141.ovl` | `games/block-shooter/game.ovl` | 与 `Block Shooter214.ovl.c` 内容相同 |
| `bin/2025.12.1/blit_test215*` | `legacy/block-shooter-215` + `experiment/start-key-215` | 单键试验，未纳入主线 |
| `bin/scrolling.c` | `examples/scrolling-test/scrolling.c` | 独立分区滚动示例 |
| `bin/mid2glcc_gtmid/` | `tools/midi-converter/` | 原 7 次提交保留对象 ID，另存实际工作树；仅调整 include 和构建路径 |
| `bin/music/midi_config.ini` | `tools/midi-converter/midi_config.ini` | 使用后期配置，原宏拼写未擅自修正 |
| `bin/music/gbas_to_c.py` | `tools/music-compiler/gbas_to_c.py` | 后期有 >126 帧拆分 |
| `bin/music/sound.s`、`clock.s` | `sdk/audio/` | W 实现包含第 4 通道，前者与修复七秒重播的备份一致 |
| `bin/music/music.c`、`music.ovl` | `examples/music-player/` | 以旧播放器为模板，临时选择曲目 |
| `bin/music/automate_midi.py`、`Makefile` | 新入口 `scripts/build.py` | 原脚本会改源码和移动文件，仅保留原件作为参考 |
| `bin/music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker` | `tools/tracker/` | 2026-03-31 时间轴版；调整 CMake 和图形加载依赖 |
| `gtb_sprite_editor_project/` | `tools/sprite-editor/` | 仅保留源码、RC 和原 Makefile；图标本地管理 |
| `runjs/` | `emulator/runjs/` 和 `.local/neutralino-20251201/` | 区分 H5 开发目录和原版 8 位发布包 |
| `gigatron-rom-master-7e50019/` | `rom/` 与 `.local/rom/source/` | 27 项输入、汇编配方、两份 ROM 指纹 |

## 找回历史

```sh
git log --oneline legacy/midi-original
git diff legacy/midi-original:midi_converter.cpp legacy/midi-working-tree:tools/midi-converter/midi_converter.cpp
git diff legacy/audio-wave legacy/audio-2025-12-16 -- sdk/audio/sound.s
git diff legacy/block-shooter-214 legacy/block-shooter-215 -- games/block-shooter/src/main.c
git show legacy/block-shooter-166:games/block-shooter/src/main.c
```

[快照索引](snapshots.md) 中的 `legacy/*` 多数仅替换指定文件，不是可执行发布版。166 为精简变体，215 为试验，均不替换主线。查看历史时优先 `git show`、`git diff`；要重编旧版可用独立工作树或将对应源码复制到新实验分支，再按构建指南恢复本地输入。不要用 `reset --hard` 回退当前工作区。
