# 导入快照索引

文件位置相对旧 `glcc-20251127-2.6.37/bin/`，`!` 后为压缩包内的单一文件。日期为原文件或压缩包的本地修改日期，并非提交时间。各快照仅替换一个源码文件，不保证能独立构建；完整 SHA-256 写入提交正文。导入顺序为方便对比而选定，不声称历史版本之间有真实父子关系。

| 标签 | 来源日期 | 相对路径 | SHA-256 前 12 位 |
|---|---|---|---|
| `legacy/audio-original` | 2025-11-29 | `music/backups/sound_org.s` | `626344b27407` |
| `legacy/audio-w1` | 2025-12-08 | `music/backups/sound1加了w指令处理过程，但是无声.s` | `984495e42481` |
| `legacy/audio-w2` | 2025-12-08 | `music/backups/sound2成功.s` | `84e80a9317dc` |
| `legacy/audio-wave` | 2025-12-08 | `music/backups/sound2波形正常.s` | `e75a3bb6745f` |
| `legacy/audio-2025-12-16` | 2025-12-08 | `music/backups/sound3-修复波形导致7秒重播bug.s` | `763d4ff2e78c` |
| `legacy/block-shooter-154` | 2025-11-29 | `2025.11.30/blit_test154精灵化.c` | `2e154e645db5` |
| `legacy/block-shooter-163` | 2025-11-30 | `2025.11.30/blit_test163修复水平滚动跳变.c` | `11e40e01efd9` |
| `legacy/block-shooter-170` | 2025-12-01 | `2025.11.30/blit_test170加子弹.c` | `320cc4fb4941` |
| `legacy/block-shooter-174` | 2025-12-01 | `2025.11.30/blit_test174加声音.c` | `7d0a7fd2904c` |
| `legacy/block-shooter-183` | 2025-12-02 | `2025.11.30/blit_test183击中改色.c` | `38c039965f61` |
| `legacy/block-shooter-189` | 2025-12-02 | `2025.11.30/blit_test189增加敌人数量.c` | `755ea5b46a05` |
| `legacy/block-shooter-190` | 2025-12-02 | `2025.11.30/blit_test190随机函数优化.c` | `5955b9586cdf` |
| `legacy/block-shooter-195` | 2025-12-02 | `2025.11.30/blit_test195自动滚动.c` | `8141bfabf71c` |
| `legacy/block-shooter-196` | 2025-12-02 | `2025.11.30/blit_test196规范敌人进入行为.c` | `dacc0b6dec0d` |
| `legacy/block-shooter-197` | 2025-12-02 | `2025.12.1/blit_test197优化敌人活跃动作.c` | `fdf7579ab909` |
| `legacy/block-shooter-199` | 2025-12-02 | `2025.12.1/blit_test199增强稳定性.c` | `20414fc89685` |
| `legacy/block-shooter-200` | 2025-12-02 | `2025.12.1/blit_test200加演示模式.c` | `e2fc988046a9` |
| `legacy/block-shooter-205` | 2025-12-02 | `2025.12.1/blit_test205增加射击间隔.c` | `80d4bf1c8047` |
| `legacy/block-shooter-208` | 2025-12-02 | `2025.12.1/blit_test208滚动之前检查.c` | `4d861068b220` |
| `legacy/block-shooter-210` | 2025-12-02 | `2025.12.1/blit_test210初步实现ai打分学习.c` | `964dbdf0d322` |
| `legacy/block-shooter-211` | 2025-12-02 | `2025.12.1/blit_test211打分3.c` | `fc3d014a7cb7` |
| `legacy/block-shooter-214` | 2025-12-02 | `2025.12.1/Block Shooter214.c` | `2eab092d829f` |
| `legacy/block-shooter-215` | 2025-12-02 | `2025.12.1/blit_test215加强按键检测（没用）.c` | `6872232139b1` |
| `legacy/block-shooter-166` | 2025-12-02 | `2025.12.1/blit_test166.c` | `06dc2dd95fd3` |
| `legacy/tracker-1` | 2025-12-17 | `music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker1imgui.zip!Gigatron_Tracker/main.cpp` | `f5e522d8b02e` |
| `legacy/tracker-2` | 2025-12-17 | `music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker2高清化1.zip!Gigatron_Tracker/main.cpp` | `745ae6f378f0` |
| `legacy/tracker-3` | 2025-12-17 | `music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker3高清化2.zip!Gigatron_Tracker/main.cpp` | `60dad96c6d80` |
| `legacy/tracker-4` | 2025-12-18 | `music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker4切换曲目卡死.rar!Gigatron_Tracker/main.cpp` | `3f126f71021d` |
| `legacy/tracker-5` | 2026-03-31 | `music/Gigatron_Tracker_gtmid2c/Gigatron_Tracker5解决拖慢.rar!Gigatron_Tracker/main.cpp` | `aa4d8d5e7985` |
