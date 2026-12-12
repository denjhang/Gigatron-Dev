# Gigatron-Dev

Gigatron 128K7 游戏、四声道音乐工具和仿真环境的统一源码库。当前游戏基线为 **Block Shooter 214**。音乐播放器独立运行，游戏还没有 BGM。日常仿真用 **H5 + Neutralino.js + WebView2**，不是 Tracker 或早期 Electron 试验。

## 先运行

本机已备好工具链和参考资源。在工程根目录运行：

```sh
python scripts/build.py game
python scripts/build.py music
```

双击 [simulate.cmd](simulate.cmd)，将 `build/Block-Shooter.gt1` 或 `build/music-chord.gt1` 拖入窗口。游戏方向键移动，A 左右射击，B 上下射击，Start 切换自动演示。桌面包需要 WebView2 和配套的 `resources.neu`。本次验证了可执行文件和内嵌 ROM，未做窗口及实机验收。

[潮汐港：水平视差、纵向取景与波纹](examples/tide-harbor/README.md) 用 `python -I scripts/build.py harbor` 编译。运行 `python -I emulator/runjs/serve.py tide-harbor.gt1`，打开[网页版自动仿真](http://127.0.0.1:8765/?gt1=tide-harbor.gt1&watch=1)，重编后会自动重载。其他程序见[网页版说明](emulator/README.md)。

新检出没有 `.local/`、工具链或 `build/`，请先读[构建与恢复](docs/build-guide.md)。不要删除旧档案；它还保留未入库的素材与原始环境。

## 找到入口

| 要做什么 | 从这里开始 |
|---|---|
| 第一次读 GLCC 和汇编 | [从一段 C 看懂 Python、vCPU 与内存映射](docs/hardware/glcc-from-c.md) · [128K7 与 ROMvX0 的精灵移植对照](docs/graphics/128k7-vs-vx0.md) |
| 了解目前能做什么 | [状态与复核结果](docs/project-status.md) · [时间线](docs/development-history.md) · [下一步](docs/roadmap.md) |
| 延续游戏 | [玩法及注意事项](games/block-shooter/README.md) · [主程序](games/block-shooter/src/main.c) · [滚动与擦除](docs/graphics/README.md) |
| 制作或播放音乐 | [PT3 直解播放器与五卷曲单](examples/pt3-player/README.md) · [声音驱动](docs/audio/sound-engine.md) · [事件编码](docs/audio/music-format.md) · [乐器宏](docs/audio/instrument-macros.md) · [Tracker](docs/audio/tracker.md) |
| 仿真与 ROM | [原版轻量桌面入口](emulator/README.md) · [128k7s8 重建](docs/hardware/rom128k7.md) |
| 接手或追溯改动 | [模块关系](docs/architecture.md) · [迁移映射](docs/migration-map.md) · [29 个快照](docs/snapshots.md) · [第三方来源](third_party/README.md) |

## 日常版本管理

在 `main` 上使用 `git switch -c feature/主题` 开始开发，每次改动只提交相关文件。先运行 `python -I tests/verify.py`，需要旧曲库时加 `--archive`。若有意改变二进制，先检查差异再更新测试基准。用 `git log --oneline -- 路径` 看变更，用 `git tag -l 'legacy/*'` 找旧版；不要再复制 `main2.c`、`最终版.rar`。旧快照标签不是稳定发布。尚未确定对外发布授权，勿公开分发参考曲库、镜像和工具包。
