# Fly · 三维群岛飞行

[Preview 1 预发布](https://github.com/denjhang/Gigatron-Dev/releases/tag/fly-2026.12.25-preview.1) · [16 秒飞行回放](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/Fly-World.mp4) · [SHA-256 校验值](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/SHA256SUMS.txt)

**在 Gigatron 128K 环境先选择 [fly3d.rom](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/fly3d.rom)，再加载 [fly-world.gt1](https://github.com/denjhang/Gigatron-Dev/releases/download/fly-2026.12.25-preview.1/fly-world.gt1)。** 标准 ROM 缺少这份 GT1 所需的专用指令。直接试玩只需这两个文件。

| 飞向雪山，锁定目标 | 降低高度，沿水道飞行 |
| --- | --- |
| ![雪峰之间的敌机与绿色准星](../../docs/images/fly/preview-1/approach.png) | ![近处岩壁、林地与水道](../../docs/images/fly/preview-1/channel.png) |
| **与拦截机交错** | **加力左转** |
| ![红色敌机从右侧掠过](../../docs/images/fly/preview-1/intercept.png) | ![海峡上空侧倾的飞机和翼尖凝迹](../../docs/images/fly/preview-1/bank.png) |

截图来自本版模拟器 VGA 输出。飞机参考 fighter-fly 提供的 [UI8 Forge fighter 模型](https://forge.ui8.ai/share/frag_1eb8944c-57b1-42ca-a909-5c2d7e517c24)，原始压缩包未附在仓库中。

## 手柄试飞

起点在 (64.5, 118.5)，高度 18，朝北。先直飞，通过矮岛后轻压下方向进入两峰间的水道。在山口按住左转，看到机翼倾斜后松开，飞机会沿新的航向飞行。拉高能看见山脊后方的岛和海岸。罗盘中的黄色 N 指北。

| GT 手柄 | 操作 |
| --- | --- |
| 左、右 | 向对应方向压坡度，持续改变航向。松手后机翼回平 |
| 上、下 | 爬升、俯冲，高度范围 7 到 46。相机和前方地形过近时自动抬升 |
| A | 机炮。准星变绿时射击可击落敌机，左上角黄点每八次命中循环 |
| B | 加力，速度从每帧 0.5625 格升至 1.125 格。可以与 A 同时使用 |

### 三维画面与专用 ROM

[新旧版相同手柄输入对照图](../../docs/images/fly/preview-1/comparison.png) 的上排是原 40 列版，下排是现在的 64 列版。左到右分别是进岛、穿过山口和加力左转。地图、起飞高度和尾追视角均有调整。

- [world.py](world.py) 汇编 vCPU7 主循环。每帧先读取 GT 手柄的六个位，推进世界坐标，在隐藏缓冲绘制地形和目标，叠加机翼凝迹、飞机和机炮，最后等到第三次刷新再交换行表。[jet.py](jet.py) 从本地 fighter-fly 的 34×46×13 体素模型离线生成七个姿态，每像素取 3×4 条射线，保留座舱、橙色翼尖与双喷口。最大侧倾 48°。
- [archipelago.py](archipelago.py) 生成 128×128 的环绕群岛。按海底坡面、林冠高度和日照区分深水、浅滩、沙岸、草地、树林、岩壁与雪顶。地图占 RAM 的 $8000 到 $FFFF，每页前 128 字节存高度，后 128 字节存六位颜色。
- [地形指令](../../rom/fly3d_native.py) $6400 投出 64 条射线。视野中央 32 条各宽 2 像素，两侧各 16 条各宽 3 像素。航向有 256 档，采样起点精确到半格，按三档比例修正画面边缘的投影。由近向远只绘制露出山脊的区间。每段顶边按材质提亮，局部水纹与岩缝用地形格坐标选色。天空按方位取云层和渐变色，每次处理两行。$6410 复制精灵的像素段。
- 低空沿每条射线采样 5、8、11、15、20、26、33、41、51、63 格。高度到达 22、27、33、39 时，依次用 46、37、30、57 格替换最近的四档。每条射线最多访问十个高度，升高后更多采样用于分辨海岸。上一版沿每条射线取 19 个距离。新版本横向更细，纵深仍有跳变，尤其是近处陡坡和远处小岛。
- [飞行指令](../../rom/fly3d_fast.py) $6430 处理手柄、8.8 定点运动与离地保护，$6440 在消隐期更新仪表和行表，$6450 绘制尾焰、准星和炮火。$6460 通过平方差查表计算敌机的相机坐标，用 [intercept.py](intercept.py) 的投影表和五档精灵绘制目标，沿视线检查 15 个点后判定锁定和命中。$6420 仍可单独检查视线。$6470 在滚转和加力时绘制翼尖凝迹。
- Mode 2 显示 160×120。顶栏占八行，场景的 56 行各重复两次。飞机和准星横向以单像素绘制。两块缓冲从第 16 和 72 页开始，页尾的 96 字节存表、代码或精灵数据。高度场不支持洞穴和悬空岩体。按列倾斜地平线近似横滚，无法倒飞。敌机中心被遮住时整架隐藏。当前无敌机还击和地形撞毁。

### 构建

以下命令假定 Fly 工作树位于主仓库的 `build/worktrees/fly`。主仓库需要备好 `games/fighter-fly-master.zip` 和受校验的 `.local/rom/source`。独立检出时请把命令中的 `../../..` 换成该仓库路径。模拟器所用的标准 ROM 和 SD 资源沿用[工程说明](../../emulator/README.md)。

```sh
python -I rom/fly3d.py --source ../../../.local/rom/source
python -I scripts/build.py fly-world --project ../../..
python -I scripts/build.py fly-stock --project ../../..
python -I emulator/runjs/serve.py fly-world.gt1 --port 8788 --compact-rom build/rom-lab/fly3d.rom
```

启动后打开[本机模拟器](http://127.0.0.1:8788/?gt1=fly-world.gt1&rom=compact.rom&watch=1)。服务把第二份 ROM 映射为 `compact.rom`。重编 ROM 后需刷新模拟器页面，GT1 则可自动重载。专用 ROM 在临时目录内组装，不覆盖标准 128k7s8。不要将加速版 GT1 单独配给标准 ROM。

[标准 ROM 地形对照版](http://127.0.0.1:8788/?gt1=fly-stock.gt1&rom=gigatron.rom&watch=1) 使用 [stock.py](stock.py) 的 vCPU7 步进和逐列裁剪。同一张地图、同样的操纵、机炮曳光和加力，28 级采样。它用于验证无加速情况下的地形，不含拦截机、凝迹和云带。

### 2026-12-25 验证

使用工程已有的 GLCC mapsim CPU 核心，GCC 的头文件路径设为本机参考档案中含 gtsim.c 的目录。程序只测试 Fly。

```sh
MAPSIM='/path/to/glcc/gigatron/mapsim'
gcc -O3 -I "$MAPSIM" tests/fly-world.c -o build/worldcheck.exe
gcc -O3 -I "$MAPSIM" tests/fly-native.c -o build/nativecheck.exe
gcc -O3 -I "$MAPSIM" tests/fly-stock.c -o build/stockcheck.exe
./build/nativecheck.exe
./build/stockcheck.exe
./build/worldcheck.exe 2400 0 320
./build/worldcheck.exe 1440 0 0 1
for n in 2 3 4 5 6 7 8 9
do
    ./build/worldcheck.exe 2500 0 0 "$n" || exit 1
done
./build/worldcheck.exe 120 1 0
```

| 测试 | 结果 |
| --- | --- |
| 加速版常规飞行 | 2,400 个变化帧，7,200 次 VGA 刷新。4 次击中，1 帧敌机中心被山体遮挡 |
| 加速版持续 A+B、转向与大幅升降 | 1,440 个变化帧，4,320 次 VGA 刷新。10 次击中 |
| 三组重复升降，编号 2 到 4 | 7,500 个变化帧，22,500 次刷新。原先共 7 次超期，优化后全通过 |
| 低飞、平飞、短转弯及另外两种升降节奏，编号 5 到 9 | 12,500 个变化帧，37,500 次刷新，全部通过 |
| 标准版 | 120 个逻辑帧，107 个变化帧，约 2.60 FPS |
| 两种渲染器各自核对 | 每种覆盖 256 个航向和 2,293,760 个地形像素，包含接缝和极端姿态 |

[飞行回放](../../tests/fly-world.c) 独立计算运动、瞄准位置和视线遮挡，并比对每次提交画面及随后完整的 VGA 输出。按输入路线各计一次，十轮加速测试共 23,840 帧、71,520 次刷新。排除每轮启动后，所有相邻提交均为三次刷新，6.25 MHz 除以每刷 104,200 周期再除以三，得到 19.9936 FPS。[原生测试](../../tests/fly-native.c) 和[标准版测试](../../tests/fly-stock.c) 反向从远到近绘制预期地形，逐像素核对近到远的实际结果。原生测试中单次地形耗时最高 273,977 时钟，含 VGA。回放取第一轮前 320 帧的实际 VGA 亮行，等时去除重复刷新并按整数倍放大。未在实体 GT 或物理手柄上测试。

加速 GT1 共 45,571 字节，SHA-256 前缀 `d8f0a623`。配套 128 KiB ROM 为 `28b8f139`。标准版 GT1 共 45,094 字节，前缀 `9eda2792`。工程标准 ROM 仍为 `3b3be025`。

## 早期尾追版

[启动尾追版](http://127.0.0.1:8787/?gt1=fly-3d.gt1&rom=gigatron.rom&watch=1)

左右压杆让飞机侧倾并横移，上下升降。准星变绿时按 A 开火，按住 B 加力。两键可以同时使用。HITS 记录命中，每四架为一组。飞机持续前飞，敌机依次接近，错过后进入下一架。当前是沿固定航线的射击原型，还没有敌方还击和自由转向。

### GT 上的空间运动

- [chase.py](chase.py) 汇编 vCPU7 的控制、投影、命中、绘制和同步。相机跟随横移与升降，按每帧 2 或 5 单位推进距离。敌机按四条路径变换横向和高度坐标。GT 按相对深度 Z 取得定点比例 q = round(16 × 80 / Z)，再按 q 与相机坐标计算屏幕位置、选取五档敌机图和命中窗口。
- [scene.py](scene.py) 对原 13 层飞机模型做滚转和俯角变换，按体素深度择近生成五个尾追姿态。海面灯标与塔柱预先按距离投影，运行时跟随飞行距离变化。远岛和云是分层背景。上部天空、中部目标、近处海面采用不同的水平滚动增量。没有全屏多边形地形。
- 两个 56 行中部缓冲轮换。每次只恢复上次占用的飞机、敌机、灯标及塔柱区域。仪表等光束扫过后再写，消隐时提交整张战场行表。标准 128k7s8 的 Mode 2 实测达到三次刷新一帧，未制作加速 ROM。

### 构建与复测

在 Fly 工作树根目录执行。使用本机 GLCC 参考档案中的 mapsim CPU 核心和 UCRT64 GCC。标准 ROM 资源准备同下文。

```sh
python -I scripts/build.py fly-3d --project ../../..
gcc -O3 -I "$MAPSIM" tests/fly-3d.c -o build/flightcheck.exe
./build/flightcheck.exe 1200
python -I emulator/runjs/serve.py fly-3d.gt1 --port 8787
```

[回放测试](../../tests/fly-3d.c) 用独立公式复核相机投影和敌机位置，在每次提交时读取行表重建预期画面，并对照随后的 VGA 扫描输出，含暗行。排除启动后共 1,200 个变化帧、3,600 次刷新，零超期。覆盖五个侧倾姿态、五档敌机尺寸、四条路径和 9 次击中。以 6.25 MHz 和每次刷新 104,200 周期换算为 19.994 FPS。视频取前 240 个逻辑帧的 VGA 亮行作整数倍放大，未插帧。未测实体板。

## 早期俯视对照版

[用 RunJS 128K 开发版加载 Fly](http://127.0.0.1:8787/?gt1=fly.gt1&rom=gigatron.rom&watch=1)。使用标准 128k7s8 ROM、Mode 2、160×120。飞机自动向前飞，按任意顺序飞过四个黄环，指示灯变绿，集齐后顶栏显示 CLEAR。

| GT 手柄 | 飞行操作 |
| --- | --- |
| 左右 | 转向，长按每两帧转 22.5° |
| 上下 | 升降，观察影子与机身间距 |
| A | 加速至每帧约 4 像素 |
| B | 减速至每帧约 1 像素 |
| A+B | CLEAR 后清除航标记录，当前位置保留 |

GT1 只取六个手柄位，忽略 Start、Select。Fly 没有专用前端或额外键位。使用原有 RunJS 手柄和运行监视器。

## 构建和验证

在 Fly 工作树根目录执行。原始模型 ZIP 从主工作树读取。首次使用前按[模拟器说明](../../emulator/README.md)备好当前工作树的标准 ROM 和 SD 资源。如果已经准备好 build/emulator/resources，无需再次组装。

```sh
python -I scripts/build.py fly --project ../../..
node tests/fly.mjs 1200
python -I emulator/runjs/serve.py fly.gt1 --port 8787
```

模型 ZIP 位于当前工程时省略 `--project ../../..`。需要 Python 3.10+ 和带有 zlib.crc32 的 Node.js，本机使用 Node 24。重编后开发服务通过 ETag 通知 RunJS 重新加载 `fly.gt1`，运行监视器按 SHA-256 匹配 `fly.gt1.map.json`。

## 绘制和时序

- [art.py](art.py) 读取本地 fighter-fly-master.zip 中的 jet-model.ts。原模型来自压缩包 README 注明的 [UI8 Forge fighter](https://forge.ui8.ai/share/frag_1eb8944c-57b1-42ca-a909-5c2d7e517c24)。34×46×13 的切片共有 2,564 个非空体素。离线投影出 16 个朝向，用 GT 六位色重新配色，生成机身、影子和尾焰的逐行数据。群岛、山脊、林地、云和航标由本项目生成。原始 ZIP 和早期俯视版的构建产物只保留在本地。
- [engine.py](engine.py) 和 [v7.py](v7.py) 直接汇编 vCPU7 指令。8.8 定点速度向量、转向、环绕、航标检测、状态栏和全部绘制都在 GT1 中运行。连续像素用 COPY，背景用 BLIT。打包时避开以 xxFF 开头的双字节地址，防止 DEEKV 在同一页内回绕。
- 地图为 256×128，位于 $0800–$87FF。顶部 8 行固定。战场外侧 78 行由 videoTable 指向地图，中央 34 行交替使用 $9000 和 $B200 两块缓冲。只在隐藏缓冲上复制背景、合成影子和飞机。横向由页内地址自然回绕，纵向跨界拆为两次 BLIT。行表在进入中央区域时抵消横向偏移，离开时恢复。每 3 次刷新在消隐期用两次 COPYN 提交 112 对行表数据。
- 机头有 16 个方向，地图始终朝北。高度有五档，影响投影距离。云层烘焙在地景中。当前原型只做俯视飞行和航标判定，没有地形碰撞、座舱、自由滚转或音频。

## 2026-12-24 回放

GT1 为 45,934 字节，SHA-256 为 `4eb21c9daeb7a548ab7faedeef522f3651f2b2d98c4a747936c9efc69eb3a32b`。标准 ROM 未改动。

[tests/fly.mjs](../../tests/fly.mjs) 通过 RunJS 的 Gamepad 模块注入标准手柄按钮，按坐标从原始地图和各组像素段重建参考画面，独立合成顶栏。逐次比对模拟器的 640×480 VGA 输出，含 Mode 2 的黑线。输入遍历全部航向、三档速度和五档高度，飞过四个航标并重置。1,200 帧、3,600 次完整刷新，帧间隔均为 3 次刷新。相邻战场图像均有变化。392 帧跨地图纵向接缝，582 帧横向回绕。刷新周期 104,200 时钟，6.25 MHz 下每秒约 19.994 帧。核对 GT1、运行监视器映射与标准 ROM，未验证实体机或物理手柄。
