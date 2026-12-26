# Karateka · Apple II 到 Gigatron

## Preview 4 · 128K 标准 GT1 版 · 2026-12-27

[离线游戏和模拟器](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/Karateka-128K7-2026.12.27-preview.4.zip) · [单独下载 GT1](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/karateka.gt1) · [校验值](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.27-preview.4/SHA256SUMS.txt) · [浏览器实测记录](verification/preview4/summary.json)

解压后，在包含 `gt` 文件夹的目录运行 `python -m http.server 8794 --bind 127.0.0.1`，打开[本地游戏](http://127.0.0.1:8794/gt/)。方向键移动，Delete 踢腿，Insert 出拳，两键同按切换架势。上岸后五秒不操作即可观看无伤演示。

| 室外对战 | 室内守卫出场 |
| --- | --- |
| ![富士山与鸟居](verification/preview4/frame000522.png) | ![门框和窗格同步移动](verification/preview4/frame001602.png) |

[手动踢击命中截图](verification/preview4/frame003646.png) · 截图来自本版 128K7S8 浏览器模拟器的原始 Canvas，保留 Mode 2 扫描线。[截图时间和校验值](verification/preview4/frames.csv) · [出招记录](verification/preview4/strikes.csv) · [跑步对照](verification/preview4/runs.csv)

## 普通 GT1 加载，内部使用 GT1Z 压缩

Preview 4 可直接交给普通 GT1 加载器。目标机仍需 128 KiB RAM 和 128K7S8 ROM，游戏不需要 SD 卡、VHD 或专用加载器。用普通加载器打开 63,638 字节的 `karateka.gt1` 即可。128K7S8 模拟器实测解压约 4.8 秒，传完文件到显示红色标题共约 5.7 秒。上岸后五秒内按右开始手动移动。看到 DEMO PLAY 后，按住方向键或 A、B 到下一个可操作动作即可原地接管，Start 返回标题。

长按右键跑近守卫时，主角会收步进入格斗架势。途中松开右键会在当前步幅结束时停下。进入架势后可松开再点按右键微调，按左后退，A 踢腿、B 出拳。玩家仍需自己攻击和防守，闸门和飞鹰仍有伤害。

[启动程序](standard.py)在公共内存运行。加载器只写最初可见的 64 KiB。启动程序先在第 3 存储区展开精灵，再在第 2 存储区展开场景和声音，最后把程序还原到第 1 存储区，将场景数据复制回低地址，恢复默认存储区并进入原来的 $0200 入口。执行地址之后没有附加数据。

构建时使用 Gigatron ROM 工程 `Utils/gt1z` 下的压缩工具。将可执行文件加入 PATH 或把环境变量 `GT1Z` 设为它的完整路径。游戏运行时无此依赖。每个存储区先生成从 $8000 开始的连续整页 GT1，经过 `gt1z -c` 压缩后用 `gt1z -d` 还原并逐字节比对。内置解码器只处理这种连续整页布局。精灵、场景与声音、程序三个流分别为 21,868、20,777、17,955 字节，保留各自的 GT1Z 文件头和结束记录。启动程序按低地址 $0800–$7BFF、再高地址 $8000 起的顺序读取，构建映射表的 `gt1z` 字段记录每段的长度和 SHA-256。

[串行加载测试](check_loader.mjs)从 ROM 菜单进入 Loader，对手柄口逐位发送每包最多 60 字节的数据。测试核对普通 GT1 的全部段、三个 GT1Z 流、解压后的四段内存和手动战斗结果，全程不调用网页快速加载函数。该测试使用模拟器，未在实体 Pluggy 或 SpiCard 上验证。

构建沿用下方原盘提取及素材生成步骤。准备好原盘 ZIP、六份 RAM 映像、动作、场景和音频数据后，在仓库根目录运行

```sh
python -B games/karateka/native.py --resident
python -B games/karateka/pair.py --resident
node games/karateka/check_loader.mjs
node games/karateka/check_right.mjs
python -B games/karateka/host.py --approach
node games/karateka/check_ram.mjs
python -B games/karateka/capture_browser.py --resident
```

**正常游玩**时，用静态服务器托管 `build/karateka/web-ram/gt`，打开根目录的 `index.html`。游戏入口在标题出现前保持纯黑，首次看到红色标题后就停止检查画面。直接打开 `index_128k.html` 会看到标准 ROM 自身的上电画面。模拟器的 JavaScript 文件逐一与仓库原文件比较。

**离线验收**使用 [浏览器采集入口](http://127.0.0.1:8796/gt/index.html)。采集服务把声音送入 OfflineAudioContext。后台标签页计时受限时，可在采集服务上用 [离线批量采集](http://127.0.0.1:8796/gt/index_128k.html?batch=1&gt1=karateka.gt1&sd=0)。该选项只改变测试页上两个 8 毫秒定时器的调度方式，每次消费 768 个音频样本。模拟时间和实际墙钟耗时会有差别。

演示回到标题后，将采集目录末尾的编号代入以下命令。第二条命令需要原先录好的 Apple II 浏览器数据。`--apple` 指向同时包含 `apple-browser` 和 `apple-export` 的目录，默认使用 `build/karateka`。

```sh
python -B games/karateka/check_ram.py SESSION
python -B games/karateka/gate_evidence.py SESSION
```

### 跑步、过门与计时

演示采用离线规划的方向键和 AB 键组合。`showcase.txt` 记录每个按键和持续的动作数，按键与玩家走相同的输入和受伤判定。全程 2,450 个操作画面，七段独立守卫特写另计 113 帧。`showcase.json` 只供测试使用，按新版动作号、旧录像动作号、长度将连续跑步段配对。原版浏览器录像最后一战败北，救人前的跑步另与原盘通关记录第 1061 至 1096 页核对。

在宫殿两次收步前，主角先后退调整起跑位置，避免冲进门扇被撞伤。第一处过门因此晚一个姿势换房。跑步核对上下身动作、落脚数和主角每步的相对位移。打斗、躲鹰与收步时机随新打法改变，视频时长也会变化。

在 `check_ram.mjs` 跑到标题后，可用 `python -B games/karateka/check_showcase.py` 单独检查对战。它使用本机 C 编译器（可设置 `CC`），把控制器输入交给主机版规则，逐项与 128K ROM 的动作记录核对。每段后退另外回放一次，只取消这一段左键，记录当时或随后四个动作内是否会受伤。回合结束时原版会重新分配双方的体力上限，核对时单独检查实际受伤标记。

本版实测命中对手 309 次，挡回飞鹰 8 次，踢开门 4 次。最后一次破门后，迎击第一只鹰的连踢中有一脚未命中。逐招记录见 `strikes.csv`，后退对照见 `evades.csv`。两份数据和浏览器截图 `showcase.png` 均位于下方验收目录。

脚步按落脚姿势和原机扬声器事件计数。上岸第一次跑动在第 14、18、22 页落脚，第 26、27 页是收步。切场提示音、收步和跑步分开统计。演示将跑步时的原始换页时间换算成 GT 刷新时刻，累计小数误差只在第一次可用刷新处取整。手动操作仍由方向键和 AB 键驱动，按敌人与动作取原版节奏。

Apple II 室外最后一页是第 2079 页。接下来，室内第 1、2 页切到被囚的女主，第 3 页主角已在合拢的红门右边，第 4、5 页起势。后面宫殿第 329、517、696、886 页才是破门动作，四次都是中段踢。运行 `gate_evidence.py` 会生成进门对照图 `red-entry.png` 和破门对照图 `door-kicks.png`。

室内两段守卫特写沿用原版 18 和 14 个动作。GT 采用跟拍，窗格、栅栏和门槛每帧同步右移两点，雪山留在远处。栅栏的五根竖杆连到横梁，门槛在屏幕扫过地面后更新，消隐期留给窗格和换页。浏览器验收检查每次亮出特写到切黑之间的连续画面。

演示中，室内五名守卫只剩最后一格体力时，分别经过 2、21、11、2、2 个动作倒下，期间没有回血。近身按住右键同时出拳或踢腿时，优先响应招式。可在 `check_showcase.py` 后运行 `node games/karateka/check_melee.mjs`，通过标准手柄输入端口复测这段操作。

屋顶和门柱在不可见区域预先展开，过门时近处的立柱遮挡人物。切场先让视频行表指向全黑行，再准备新场景和人物。最后一次换表同时装入演示指示栏。浏览器记录中的整幅图像保持不变时只保存一次，所以多个动作可以对应同一张离屏后的空景。

验收文件位于 `build/karateka/ram-test`。其中 `runs.csv` 列出各段原版页码、跑步姿势数、落脚次数、首末姿势间隔和横向净位移。位移以 Apple II 高分辨率点为单位，按每列七点并扣除镜头移动。`portals.csv` 记录实际画面中脸部可见的最左一列，遮挡和出画时留空。`scan-report.json` 记录每个动作对应的浏览器画面和每次黑场。

### 资源与画面

- 构建器核对原盘摘要和六个加载阶段的内存。527 个姿势共用像素块、行和相同的尾部数据，解码后逐行回验。两名角色直接在后台缓冲区合成。
- 近景和远景分开绘制。山顶固定在第 81 列，山脚以暗蓝背坡连接雪线。海岸保留原版两处岩台，底部九行各有独立轮廓。上岸后，栏杆按镜头位置向左移。守卫独跑的室外特写中，鸟居屋顶、立柱和投影跟随栏杆每个动作向右移两点。闸门外的栏柱会保存和恢复遮住的雪山像素。
- 宫殿内按人物位置投影步伐，入口走廊使用同一个透视门框的镜像。牢门内外共用蓝色门板和倾斜门槛。
- 片头和剧情仍有按原素材提取的压缩背景与局部变化数据。程序在内存中解压，音乐用原事件驱动波表，语音从原盘的 256 字节位流展开，短音效保留采样。波表时序和原机扬声器录音仍有差异。

## Preview 2 · 2026-12-23

[下载离线运行包](https://github.com/denjhang/Gigatron-Dev/releases/download/karateka-2026.12.23-preview.2/Karateka-128K7-2026.12.23-preview.2.zip) · [发布说明](https://github.com/denjhang/Gigatron-Dev/releases/tag/karateka-2026.12.23-preview.2) · [截图时刻与校验值](verification/route-a6322308/timing.csv) · [浏览器验收](verification/route-a6322308/README.md)

解压后在含有 `gt` 子目录的文件夹运行 `python -m http.server 8794 --bind 127.0.0.1`，用浏览器打开 [GT 游戏](http://127.0.0.1:8794/gt/index_128k.html?gt1=karateka-1984-128.gt1)。如需启用声音，单击模拟器画面。GT1 和 SD 数据须配套使用。源代码仓库不包含原盘和本地录制缓存。下文的 8784 等端口供开发调试，发布包使用上面的 8794 端口即可。

| 标题 | 月下塔楼 |
| --- | --- |
| ![红色标题和移植署名](verification/route-a6322308/frame000016.png) | ![月下塔楼](verification/route-a6322308/frame000368.png) |
| **上岸后等待接管** | **第一场交手** |
| ![主角在海岸站定](verification/route-a6322308/frame000469.png) | ![与守卫交战](verification/route-a6322308/frame000531.png) |

这些图直接取自标准 ROM 网页模拟器的 Canvas，保留 Mode 2 扫描线。下文按时间记录各阶段方案，早期的独立音频实验和单文件演示有各自的测量范围。当前构建见下方的本地复验记录。

使用同一构建的本地网页目录时，在仓库根目录运行 `python -I games/karateka/package_preview.py` 可重新打包 Preview 2。打包程序会核对 GT1、SD、ROM、模拟器脚本和实测截图。

## 原生游戏

测试版使用 karateka-sd.gt1 (`build/karateka-sd.gt1`) 和同一构建的 karateka.vhd (`build/karateka.vhd`)。128 KiB、标准 128K7S8 ROM、GTB3、Mode 2。部署时在仓库根目录运行 `python -I games/karateka/pair.py`，再运行 `python -I games/karateka/web.py --pcm-text`。日常游戏入口保留仓库模拟器的界面和声音设置。自动验收使用下文单独的静音采集端口。

开机直接进入红色标题。无人操作约 5 秒后自动滚动故事。按一次 A、B 或 Start 进入故事概要，松开再按进入月下塔楼。塔楼、反派和公主的剧情、山崖入场均锁定播放。爬上山崖，主题曲结束后原地等候 300 次刷新。玩家可以接手。若期间没有操作，开发版会在顶部中央显示黄色 DEMO PLAY，左上角单独显示方向键和 A/B。演示通过玩家按键接口战斗。游戏忽略 Select。

| 操作 | GT 模拟器键盘 |
| --- | --- |
| 手动开局 | 标题按 Delete，松开后再按一次。爬上山崖后 5 秒内按方向或 A、B 开始操作。自动战斗中按方向键或 A、B 原地接管，Start 返回标题 |
| 故事概要 | 按住 ↓ 加速，↑ 向回卷，松开恢复自动滚动。Delete 进入月下塔楼 |
| 切换架势 | A+B（Delete 和 Insert 同按） |
| 移动 | → 前进，站立时向右跑。格斗时 ← 后退 |
| 格斗 | Delete 或 End 踢腿，Insert 或 Home 出拳。配合 ↑ 或 ↓ 打上段或下段，单按打中段 |
| 鞠躬 | 按 ← 停跑，在站立姿态按 B（Insert 或 Home）。首名守卫在距离合适时会回礼 |
| 回片头 | PageUp |

从山崖到城门，再进宫殿和内殿。闸门前踢出机关，等门升起再收势冲过。宫殿踢门，按飞鹰高度选出招段位。决战后收势跑过走廊，带格斗架势接近公主会触发反击。团聚和片尾曲结束后回到片头。

### 2026-12-23 Preview 2 修复记录

[本地运行](http://127.0.0.1:8784/gt/index_128k.html?gt1=karateka-1984-128.gt1) · [本地复验记录和网页实录截图](verification/route-a6322308/README.md)

本地 GT1 `a6322308` 配套 SD `a9a73930`。无输入演示和方向键加 A/B 回放均无伤通关，2,929 步全部显示。修复山崖末战倒地、胜利曲和换景丢帧。网页录音全程没有缓冲中断，48 次语音均通过波形和响度检查。3,484 张变化画面逐像素匹配，仍有 9 个画面间隔超出一次刷新的容差。严格实时验收尚未通过。

长缓冲入口加载同一 GT1。模拟器按文件名使用已有的 200 毫秒起始缓冲。原来的 `karateka-sd.gt1` 入口使用 80 毫秒起始缓冲。两者的音频调度结果应分开记录。

### 标准 ROM 实速音画校验

[本地复验记录和网页实录截图](verification/route-a6322308/README.md) 对应最新构建。上一轮的[问题定位和原始截图](verification/route-8c002437/README.md)保留作对照。请分别检查动作是否实际扫描、浏览器是否展示同一张图、每次停留时间是否达标。

使用现有的 `verified` 引脚跟踪和同一构建的原版 128K 网页。在本地启动 `python -I games/karateka/capture_browser.py --offline`，打开 [静音实速采集入口](http://127.0.0.1:8792/gt/index_128k.html?gt1=karateka-1984-128.gt1)。标题自然推进，游戏通关返回红色标题后等当前音频批次写完。校验直接读取本地录制，保持浏览器的实际经过时间。使用 `--fast` 的录制只适合检查顺序和内容。

```powershell
$session = '20261223-141649-offline-e3dd40e1'
$wave = "build/karateka/browser-captures/$session/audio.wav"
python -B -I games/karateka/check_canvas_route.py $session
python -B -I games/karateka/check_browser_route.py $wave verified
python -B -I games/karateka/audit_campaign.py $session --archive ../../../build/karateka
```

以上路径以专属工作树为起点。`--archive` 指向含 `apple-browser` 和 `apple-export` 的原盘缓存目录。前两个检查会在发现误差时返回非零并写入报告。第三步仍需读取两份报告，按浏览器提交日志逐段定位偏差，另外检查原盘状态、乐曲次序及动作显示。诊断不会更改录音、校正速度或覆盖固定时钟的判定。

### 宫殿背纹与过门动作

| 赤间抬臂 | 公主穿过门洞 |
| --- | --- |
| ![赤间抬臂，白色袖口与红色衣袍相接](screenshots/sleeves/gesture.gif) | ![切到室内后，公主继续向右走](screenshots/sleeves/passage.gif) |

[宫殿全段静音回放](screenshots/sleeves/palace.gif) · [帧号与校验值](screenshots/sleeves/frames.csv) · [开发版扫描记录](verification/sleeves.json)

参照[原先的身形](screenshots/proportions/old-akuma.png)，保留六像素肩宽、四像素腰身和袍摆两侧白边。上一次把白圆纹放大到七像素，连肩膀也被撑宽了。这次在原有肩宽内放入四像素宽的小圆纹。托鹰的袖子从鹰尾下方接到衣袍，另一侧按手臂高度补齐袖子和红肩之间的空隙。三个镜头共 124 页，逐页核对背纹、衣袍、两侧袖口和脚下地面。[垂臂](screenshots/sleeves/akuma.png) · [抬臂途中](screenshots/sleeves/lifting.png) · [伸直](screenshots/sleeves/raised.png) · [反向镜头](screenshots/sleeves/guard7.png)

公主经过赤间身后，走到远侧门柱前方。前景门柱最后绘制。原盘片头第 286 页在右门洞内切镜，第 287 页从房内左门洞接上。走路使用原盘第 297 至 300 页无遮挡的四个姿势，按发顶对齐，避免裙角摆动影响步幅。过门两侧各检查十页，并复查两段守卫进出门的镜头。回放直接使用网页画面，按采集的模拟器音频时钟定时，保留扫描线。

### 富士山与门框边缘处理

| 早期构建 | 当前开发版 |
| --- | --- |
| ![原有黑边的雪山和鸟居](screenshots/architecture/torii.png) | ![雪沟分叉和山脊暗部](screenshots/sleeves/torii.png) |
| ![旧版朱门和角板](screenshots/architecture/entry.png) | ![细分后的朱门上沿和暖色角板](screenshots/edges/entry.png) |
| ![旧版宫殿门楣](screenshots/architecture/closed.png) | ![新版宫殿门楣](screenshots/edges/closed.png) |
| ![旧版破门动作](screenshots/architecture/breach.png) | ![新版破门动作](screenshots/edges/breach.png) |

[雪山截图索引](screenshots/sleeves/frames.csv) · [门框截图索引](screenshots/edges/frames.csv) · [当前扫描和浏览器检查](verification/sleeves.json)

富士山恢复早期的山脊和雪沟。两行共用一条扫描线时，选取保留细沟和分叉的那一行。只在山体外沿用蓝色过渡。首战第 46 个动作中，山顶周围 57 × 19 像素里有 298 个纯白点。早期版有 307 个，[过度平滑的版本](screenshots/edges/torii.png)只剩 226 个。门楣用冷灰和浅蓝过渡，红门的金属饰件用偏暖的高光。白色门柱、角色和血量标记仍保持清晰的像素边界。

单像素过渡色由背景压缩流直接编码，色值保留 RGB222 的全部六位。朱门和鸟居共用相同的缓冲分配策略。若门框和山坡需要的独立行数超出预算，构建会报错，避免自动舍弃斜线上的层次。这里的截图来自 128K7S8 模拟器的原始 Canvas，保留 Mode 2 的扫描线。

### 开发版建筑与角色

| 山崖鸟居 | 城门内侧 |
| --- | --- |
| ![两道斜梁与柱脚](screenshots/architecture/torii.png) | ![朱红门扇、金属角件和门缝](screenshots/architecture/entry.png) |
| 落闸 | 牢门关闭 |
| ![铁闸横档与五根闸条](screenshots/architecture/grille.png) | ![公主身后的木门和门槛](screenshots/architecture/cell.png) |
| 踢门前 | 踢门瞬间 |
| ![蓝色门扇](screenshots/architecture/closed.png) | ![门扇移开，保留两侧门框](screenshots/architecture/breach.png) |
| 飞鹰回转 | 赤间踢腿 |
| ![蓝色双翼和白色头部](screenshots/architecture/falcon.png) | ![踢腿时保持连续的红色裤腿](screenshots/architecture/akuma.png) |

[网页实录索引](screenshots/architecture/frames.csv)和[验收记录](verification/architecture.json)对应本轮开发版。下方教学演示一节保留上一次测量的截图和数据。

- 对照原盘山崖第 48 页，在 160 × 120 画面上分别画出梁面、背光面和立柱。鸟居场景两套人物缓冲区共用脚下五行静态地面，省出的五行留给屋梁。过场特写直接调用同一份场景绘制代码。
- 红门的白色角件沿门扇透视排列。旧 SD 版的铁闸上方留空，无卡版补回了横档上方的五根竖杆。宫殿门的上段位于静态区，人物活动区绘制下段。两段在击中时的同一次消隐内移除。牢门和门槛沿同一条水平线闭合。
- 重画飞鹰展翅、收翅和俯冲等六组双向姿势。在赤间腿部，只填充上一行和下一行都有红色裤料的单行空隙。检查脚踝与两腿之间的负空间时保留黑底。

### 开发版教学演示

| 首战互相行礼 | 守卫单独入镜 |
| --- | --- |
| ![首战行礼与居中的演示标志](screenshots/teaching/bow.png) | ![守卫特写与完整血量标记](screenshots/teaching/guard.png) |
| 闭合后的门扇 | 高踢接触帧 |
| ![门框与门槛](screenshots/teaching/door.png) | ![高踢与守卫轮廓](screenshots/teaching/kick.png) |

[实录索引与校验值](screenshots/teaching/frames.csv) 对应本地开发版。详见[开发版测试数据](verification/teaching.json)。原版逐动作比较用 input，教学演示用 verified 和 lesson。

[规划程序](lesson.c) 在电脑上用游戏的战斗规则试走多条路线，丢弃受伤的分支，奖励闪避和招式变化。[输入记录](lesson.txt) 保存方向键和 A/B 的按住时长，单位是一次游戏动作。GT 逐步读取它并按上次按键计算新按下的键。按钮灯显示当前输入，松开后动作可能还在继续。演示不写入敌人的位置、血量或动作。

首战先往右跑，点左停下，保持站立按 B。主角在第 20–27 个动作行礼，守卫在第 23–30 个动作回礼。演示在第 37 个动作按 A+B，第 40 个动作进入格斗架势。录制的 Apple II 操作没有这次停步，原操作回放仍在第 23 个动作进入架势。两条路线分别验收。

过场里的守卫向赤间行礼和首战互相行礼是两段不同的动作。七场敌人特写保留原始翻页顺序、出场人数和音效，改用战斗精灵、足底基线和 5 像素间距的血量标记。地面使用连续色块。标准 Mode 2 的显示扫描线仍会出现在整张截图中。

## 运行 Apple II 对照版

在仓库根目录执行 `python -I games/karateka/web.py`，打开[网页版游戏](http://127.0.0.1:8784/)。也可直接打开[山崖对拍](http://127.0.0.1:8784/reference.html?scene=2)或[决战对拍](http://127.0.0.1:8784/reference.html?scene=5)。只监听本机。首次在没有依赖缓存的机器上运行时，先执行下方的 `--fetch --build`。需自行提供原有的 `games/Karateka (1984)(Broderbund).zip`。DSK 长度为 143360 字节，SHA-256 为 `4399db1c5469299f6a519abd890456ba1bbba70596d72096f1db4a84e5669370`。

### 标题、手动游戏和演示

标题按 Enter、空格或「开始游戏」开局。实战用左右键移动，空格切换架势，Q/A/Z 为上中下拳，W/S/X 为上中下腿，P 暂停或继续，Esc 返回标题。浏览器可能需要手动点「开启声音」。GT 取景只影响显示，默认使用 Apple II 彩色原图。

- `title.mjs` 在第 13,430,298 周期截取原版片头第六次翻页的完整标题。标题显示期间，`campaign.mjs` 从复位启动 Disk II，模拟 Ctrl-Q 跳过长片头，选择键盘操作。保留[完整片头入口](http://127.0.0.1:8784/reference.html?scene=0)。首次进入山崖时有开场音乐，结束后才能移动。
- 参考本地 `codex/kung-fu` 工作树的 `idle_title()` 和 `demo_keys()`。Kung Fu 计满 300 次空闲刷新启动演示，按住方向键会重置计时。网页版按前台实际时间计满 5 秒，按键或触摸按住期间不计时，释放后重新计时。演示按 Enter、空格或点击画面返回标题。自动演示放完一遍片尾曲回标题，手动游戏保留原盘结束循环。
- 手动与演示共用原盘战斗和加载程序。演示每 0.2 秒向原版键盘送入一次按键，按模拟器周期调度。只读取角色位置、架势、机关与敌人状态来选键，不写血量、不改关卡、不装入中途存档。第 12 名对手倒下后在横坐标 29 处触发闸门后退，闸门上升时起身冲过，进入宫殿。宫殿踢门，用上段拳迎击飞鹰。决战后解除架势接近公主。
- 早期固定间隔测试 (`build/karateka/web-playthrough.json`)和变化间隔测试 (`build/karateka/web-playthrough-jitter.json`)是已有的 Apple2js 自动游玩记录。新一轮原盘浏览器从冷启动录制的结果、决战胜利段的来源均另列在下文。对拍只读取原有数据。

### 原盘对拍工具

暂停后切换画面比例可看同一帧。「下一次翻页」会运行到下一次显示页切换，最多运行 1200 万周期。「保存显存」保留原始 8192 字节 HGR 页。加速和单步时静音。场景直达已开启键盘，冷启动按 K。左右键移动，空格切换架势，Q/A/Z 为上中下三段拳，W/S/X 为三段腿。网页只显示 HGR，冷启动时不会显示文本模式提示。

## Apple II 对照页的画面选择

保留原始人物数据，先用同一批原版动作试取景。格斗暂选 **80%**。以原高 46 点的姿势为例，三档高度约为 29、37、46 点。片头和城堡默认显示彩色原图。

|预览|原画区域|取舍|
|---|---|---|
|全屏缩放|280×192|保留整幅构图，横纵比例稍有不同，手脚细节容易丢失|
|折中 80%|200×150，从第 42 行开始|横纵都按 5 缩 4，保留腿部轮廓和较多场景|
|人物 1∶1|160×120，从第 72 行开始|保留人物区域原始点阵，屋顶和两侧景物裁得更多|

后两档按双方位置取景，底部 8 行按血量单独重画。相距较远时优先保留双方中心左右各 36 点，中间地面和背景横向压缩。这样会改变远距离的视觉间距，原版坐标、帧序、攻击距离和判定都保持原样。近身时视窗随双方中点平移。80% 用覆盖面积投票，非黑色加少量权重，避免细线在缩放后断开。GT 六位色值依次为黑、紫、绿、蓝、橙、白（`00 32 0D 38 07 3F`）。浏览器用 Apple2js 的 HGR 彩色解码，静态图集用 `hgr.py` 近似还原相位和相邻白点。显示器色差和模拟视频失真未校准。

同帧三档 (`build/karateka/scale.png`)和四组构图 (`build/karateka/framing.png`)从左到右为全屏、80%、1∶1。人物组合 (`build/karateka/fighters.png`)标注下身、上身、朝向和头部编号。组合图固定落点，像素奇偶会影响颜色，不能把每一格都当作自然游戏帧。

## 重建与核对

使用 Python 3、Pillow、C11 编译器（可指定 `CC`）和 Node.js，本机使用 Node 24。所有生成文件、第三方源码与原盘副本只放在忽略目录 `build/karateka/`。缓存存在时去掉 `--fetch` 即可离线重建。

```powershell
python -I games/karateka/web.py --fetch --build
python -I games/karateka/analyze.py
node games/karateka/compare.mjs
node games/karateka/framing.mjs
python -I games/karateka/preview.py
```

`web.py` 核对 [Apple2js](https://github.com/whscullin/apple2js/tree/ee0aed25f73c69d0245e86a2a5fccb3324c3056c) 和 [cpu6502](https://github.com/whscullin/cpu6502/tree/dca469ab95e38a3fa1a63e95be2f65aa155dc86d) 的压缩包 SHA-256，按上游锁文件校验 TypeScript。`apple-build.mjs` 只转译本地所需模块。`machine.mjs` 使用 NMOS 6502、II Plus ROM、Disk II、扬声器和 HGR 彩色渲染器。

- `disk.py` 重建 6 份 RAM 与扇区对应关系。`recover.py` 结合静态控制流与运行记录，输出引导、读盘、搬移、5 个加载器和 6 个场景的带磁盘偏移反汇编。`disk.src` 逐字节重编码与原盘一致，未知数据保留为原始字节。
- `cpu.py` 和 `runtime.c` 提供指令执行与按地址生成的低层 C 版本 `lifted.inc`。两者比较轨迹、声音边沿、显存页和最终 RAM。低层 C 仍有 6502 寄存器和自修改代码处理。`$FCA8` 延时参考 [Apple II ROM 的 WAIT 例程](https://6502disassembly.com/a2-rom/APPLE2.ROM.html)。场景测试到达重新读盘入口或周期上限就停。
- `compare.mjs` 另用 Apple2js 从复位开始读盘，9,819,029 周期到达 `$B77C`，`$0800..$BFFF` 与首份重建 RAM 一致。再分别用同样的场景 RAM 和输入回放，逐页核对显存、翻页周期、扬声器边沿和终止 PC。人物组合单独对比绘制后的整页。
- 本次两轮各通过 50/50 组，包含 6 场景、4 组键盘回放、31 个乐谱入口、8 个音效入口和 1 组 111 个姿势。合计 2,293 张场景页（含初态）、111 张姿势页和 125,882 次扬声器翻转。低层 C 本轮没有回退到通用指令执行。`motion.h` 的结构化实现另与原版 3,963 次完整动作调用逐次核对 16 字节人物状态和攻击计数。
- `framing.mjs` 检查两档取景宽度的横坐标单调性、边界和人物保护区域，检查 4 组实帧三档输出是否为 GT 六位色。详细报告见 coverage.json (`build/karateka/coverage.json`) 和 compare.json (`build/karateka/compare.json`)。

## 反编译笔记

### 磁盘与场景

`$B715` 将磁道 `01..0A` 按每道扇区 `F..0` 倒序读入高页 `A7..08`。`$2100` 将 `$2800..$3FFF` 搬到 `$A800..$BFFF`，再将 `$2000..$27FF` 搬到 `$0000..$07FF`。后续 5 张表在磁盘偏移 `$0A00..$0E00`，`$BE95` 先读取两页 HGR 再按散列表加载，随后 `$A100` 重排内存。不同场景相同地址可能是不同程序或图形。入口按场景编号 0 到 5 分别为片头 `$B77C`、月夜城堡 `$0250`、山崖 `$02B4`、城门和宫殿 `$B700`、决战从保存的栈恢复到 `$1BF9`。

### 人物、动作和命中

- `$7006/09/0C/0F` 在工作区 `$20..2F` 与主角 `$60..6F`、对手 `$70..7F` 间存取。`$20/21` 是下身与上身编号，`$22` 每单位 7 点，`$25/26` 为序列游标，`$27/28` 为步进，`$29/2A/2B/2C/2F` 分别用于移动、段位、攻击码、朝向和架势。
- [motion.h](motion.h) 还原 `$6400..$653B`。下身序列 `$6300`、位移表 `$6360`、上身序列 `$63BE`。逆放撤销上一帧位移，朝左再取反。`FF` 停止该序列。下身 `80` 同步两层为 2 至 4，攻击码 0 至 2。上身 `84/86` 选择 22 至 24 或 25 至 27，攻击码 3 至 8。`81..83` 控制转段和回跳。
- 键盘 `$6E69`、守卫决策 `$6B00`、指令分派 `$6540`。山崖主循环 `$B7C1`，`$7600` 翻页并处理声音。`$B92B` 清除 `$40/41`，`$7366` 检查命中，主角受击检查受绘制页 `$20` 限制。`$7207` 处理伤害，血量在 `$B6/B7`。
- `$6811` 组合人物，`$68B3` 处理左向。下身 42 项、地面遮罩 42 项、上身 38 项分别从 `$6000/$60A8/$6226` 开始。`$6987/$6A6C` 选择头部，`$1903/06/09/0C` 处理锚点、镜像和移位。`$19E6/$1BF2` 会切换 ORA、AND 和 NOP。`motions.json` 保存序列和定位数据。`sprites.json` 索引 318 个去重图块及来源，含字形、遮罩和背景。

### 音频

`$0D00` 从 `$F7/F8` 指向的乐谱取速度与扬声器地址高字节。普通事件占三字节，包含时长与周期计数，高字节符号位标记休止。`FD` 改写 `$0D79` 的 LDY 立即数，`FE` 换为两个 NOP，`FF` 结束。`music.json` 保留 478 个事件，含控制符和跨场景重复主题。音效覆盖 `$0C40..$0C52` 七个入口和 `$0DC0` 位流例程（测试参数 `$BA=30`）。每个有声测试保存 `edges.bin` 和 44.1 kHz `speaker.wav`，以 `$C030` 翻转周期为对拍依据。

## 原盘音频和早期独立测试

早期素材测试只说明编码和播放能力。当前游戏的验收必须检查 GT 运行时发出的音频和实际输出的画面。

### 原盘到可写波表

- 31 个乐谱入口有 16 份乐谱。按实际扬声器翻转周期和返回时间比较，另有 3 种跨页时序。只有翻转序列和时长均相同的版本才共用编号。`check_cues.mjs` 从 35 个 JSR 进入原程序，逐次核对指针、时长、每次翻转、返回地址和两种静音条件，确认决战 `$B819` 再次进入同一段。测试未遍历全部剧情分支。
- `voices.mjs` 检查六份场景中的播放程序和 `$0E00..$0EFF` 原始数据，用 Apple2js 执行 `$0DC0`。这是同一段 256 字节的 1 位采样。`$BA` 取 30、40、18、4、5、6、7，`$9B` 起始最高位分别取 0、1。每个版本都保留实际速度与起始状态，结束时最高位为 1。与 7 个短音效分开处理。
- `gt_audio.py` 以 Apple II 的 1,023,000 Hz 时钟记录每一次翻转。按标准 ROM 每秒 31,250 条扫描线的输出时序积分。GT 通道一每个采样使用 6 位幅值，其他通道保持常量。每次刷新有 521 条扫描线、130 次有效音频更新，约 7.80 kHz。每帧一次保持 5 行，其他保持 4 行。每 521 个波表位置补一个重复值，补偿消隐期舍弃的混音位置。
- 语音用每条扫描线的脉冲面积作目标，预留 20% 幅度余量，用 205 抽头、3,630 Hz 低通滤波器对残差加权，保留全带宽误差项。在离线构建时迭代 36 次求出 4 或 5 行保持期间最合适的合法幅值。采样直接写进 GT1。音效与语音按原始目标字节存储，音乐用无损游程压缩。`stream.s` 每次向可写波表的空闲半区填入 32 点。
- `listen.py` 从模拟器实际 OUTX 逐行读数生成 31,250 Hz WAV，原盘用 44,100 Hz 重建。两者试听增益和去直流时间常数一致，合并对比时把 GT 重采样到 44,100 Hz。`check_voice.py` 比较 250–3400 Hz 波形，不搜索时移或拟合增益。14 个版本的相关系数为 0.98247–0.99868，直接积分时最低 0.91849。GT 在该频带比原盘低 2.04–2.96 dB。此指标反映波形保留程度，不能代替人耳听辨或实机测量。语音报告 (`build/karateka/voice-quality.json`)

### 标准 ROM 测量范围

`lab.c` 在 160×120 的彩色山崖场景演示两名角色轮流攻防。使用 80% 人物、9 个姿势各两个朝向，分块绘制到备用缓冲区，再切换 34 行的 videoTable。为按时补充波表，使用 Mode 3，每四条扫描线点亮一条，画面比 Mode 2 暗。演示只覆盖编排动作与平坦背景。

`check_gt.mjs` 核对标准 128K7S8 ROM 与每个 GT1 的 SHA-256。6.25 MHz、128 KiB 条件下，六包累计 8,750 次刷新提交 3,647 帧，各包平均均为 25.00 fps。相邻画面格斗区均有变化，间隔为两或三次刷新，最长提交间隔 55.18 ms。8,738 次格斗区扫描检查未发现撕裂。40 段合计 668,860 个波表位置，2,675,413 条扫描线的 OUTX 与 GT 目标数据逐点一致，单段最大时长差 0.1275 ms。此结果限于自动轮播、模拟器时钟及 GT 量化精度。原始 Apple II 脉冲无法在该采样率下逐周期复现。测试报告 (`build/karateka/gt-performance.json`)

## 原生版的重建和验证

在仓库根目录执行。以下命令复用 `build/karateka/` 已存的原盘翻页、HGR、按键、语音和人物图集。Apple II 本轮冷启动只录制一次。不要用再跑一次原盘来覆盖已录基准。已有缓存时，重新构建和验证 GT 可独立进行。需要 Node、仓库 GLCC、主机 C11 编译器和 Python 的 NumPy、Pillow、SciPy。导出录像还需要 FFmpeg、ffprobe。

```powershell
python -I games/karateka/host.py
python -I games/karateka/native.py
python -I games/karateka/pair.py
node games/karateka/scan.mjs 4700 --card --mixed --capture-voice
node games/karateka/scan.mjs 4700 --card --mixed --edges
node games/karateka/scan.mjs 4700 --card --mixed --chord-probe
node games/karateka/scan.mjs 4700 --card --scroll --actions=6
python -I games/karateka/check_film.py scroll
node games/karateka/scan.mjs 94000 --card --verify --capture-voice --capture-pins
node games/karateka/scan.mjs 94000 --card --serial --verify --capture-voice --capture-pins
node games/karateka/scan.mjs 94000 --card --idle-demo --capture-voice --capture-pins
python -I games/karateka/host.py --lesson
node games/karateka/scan.mjs 94000 --card --serial --lesson --verify --capture-pins
python -I games/karateka/check_demo.py --idle
python -I games/karateka/check_portals.py
python -I games/karateka/check_court.py
python -I games/karateka/check_transitions.py --campaign
python -I games/karateka/audit_frames.py mixed input
python -I games/karateka/check_film.py mixed
python -I games/karateka/check_film.py input
python -I games/karateka/surface_check.py mixed verified input idle-demo lesson
python -I games/karateka/check_speed.py verified input idle-demo
python -I games/karateka/check_cadence.py input
```

### 逐帧检查方法

- [双机页](http://127.0.0.1:8784/pair.html) 在同一窗口执行 Apple2js 和标准 ROM 模拟器。点「手动首战」，用下方按键逐步操作。「双方各走一帧」让原盘翻一页、GT 提交一次动作。两台时钟独立，不能按墙钟时间或浏览器动画回调计帧。
- [逐帧页](http://127.0.0.1:8784/frames.html) 选场景后可按左右箭头逐帧查看。开关「原始 HGR」看原盘色相。差图始终以 160×120 彩色目标图为基准。红色代表原盘独有，青色代表 GT 独有，黄色代表两边都有但颜色不同。可按声音触发、声音差异或动作差异筛选。箭头前为原盘值，箭头后为 GT 值。CSV 保留全部记录，包括重复帧、没有配对的帧和两次提交之间未出现完整扫描的帧。
- [opening.mjs](opening.mjs) 从片头入口执行，按每次翻页保存 8 KiB HGR 和扬声器事件。[trace_game.mjs](trace_game.mjs) 从复位沿键盘通关路线记录实战。[reference_frames.mjs](reference_frames.mjs) 生成 511 页片头、1 张序章快照和 5,480 页实战及过场。序章取自载入后的显存。共 5,992 个对照位置。
- [scan.mjs](scan.mjs) 逐周期采集模拟器 RGB、同步和 OUTX。每四条扫描线保存首行颜色，检查另一亮行的差异和暗行漏光。另记开始和结束显存、提交时刻及播放编号。Mode 2 的亮行掩码为 0101，纯黑画面为 0000。某次刷新与起止显存均不同会标为可疑，仍需检查是否有可见撕裂。
- [audit_frames.py](audit_frames.py) 按原盘翻页号核对过场。实战按每次遭遇开始后的动作序号配对，GT 在扫描到第 58 行前可以切换动作缓冲，换景时也可能提前清除 ready 标志。取提交后第一次扫描到第 58 行的实际输出，选择只依据时钟。用每次刷新的第 515 行时刻减去 49,600 个时钟得到人物区起点。另计从第 0 至 119 行均处于同一次提交、画面与提交一致的稳定刷新。GT 与原盘路线不同，配不上同一序号的记录保留在各自轨道。动作状态比较双方的上下身、横坐标、架势及血量，共十项。状态吻合也可能有取景、遮挡或着色差异。
- [verify_pair.py](verify_pair.py) 核对镜像哈希、自动演示和手柄端口回放各次提交、片头标题停留、过场实扫、音轨顺序和 DAC。GT 的两条路线复用同一策略。手柄端口回放关闭演示，由主机生成按键并在程序读入时送到模拟器。真实手动测试另列。全程更新率按 6.25 MHz 下第一次到最后一次动作提交的时钟差计算，包含这段内的音效、语音、音乐和换景。初始片头和末次动作后的片尾不计入。对战栏保留同一遭遇中相邻两次都处于 DUEL 的间隔。

### 2026-12-22 双机记录

[首战 55 步](http://127.0.0.1:8784/frames.html?build=mixed&scene=2&id=9) 覆盖山崖第 9 至 63 帧。向前跑 15 步，切一次架势，松开 3 步，再前进 1 步。随后中腿 19 次、上拳 3 次、后退 2 次、前进 2 次、下拳 4 次、上腿 4 次。第 9 帧为初态。双机截图包括山崖跑步 (`build/karateka/coast-final-20.png`)、转入格斗 (`build/karateka/coast-final-29.png`)、守卫受击后 (`build/karateka/coast-final-48.png`)和主角受击 (`build/karateka/coast-final-63.png`)。同一串操作另用原盘和 GT 手柄端口重放，核对每次动作及实际显示。

- [pad_trace.mjs](pad_trace.mjs) 记录原盘 $6E6C 读到的键码。当前演示使用已保存的按键流，不再重新录制。存放方式和覆盖场景见下文。手动游戏从串行手柄取输入。人物、敌人、受击、镜头和随机数由原生逻辑推进。
- [world.h](world.h) 处理停跑、切换和未打完的拳腿指令。第 28 帧双方切到 8/8，第 38 帧守卫剩 13 点，第 63 帧双方各 12 点。主机模型另比对随机数和镜头寄存器。
- [native_art.mjs](native_art.mjs) 调用原盘绘制例程，补足走动时上身 28、29 的组合。按原盘 $74C0 的轻重、段位、位置和色相绘制命中闪光。新增 50 张守卫跑步图。共 527 个组合、520 张独立图，第三存储区占 32,265 字节，第二存储区的资源共占 15,235 字节。随机按键 2,000 局、607,570 次更新覆盖 439 种人物组合，均在图集内。Akuma 原表缺少上身 27，低拳收势使用本体加守卫前臂。
- [game.c](game.c) 使用 44 行双缓冲。进入山崖城楼时，在后台准备新屋顶，保留旧人物直至下一次提交。血条另行缓冲。山崖滚动区的尾端只延展无遮挡的天空和围栏。行进时按 200 点取景窗计算倒地守卫和主角的位置。[精灵编码](pack_actors.py)和[绘制例程](display.s)在第 89 行以下按像素跳过透明部分，保留原地板。人物按原盘约 80% 取景，背景行有合并，地板、血条和部分遮挡仍有差异。
- [entrances.json](entrances.json) 标出 7 段守卫镜头。原盘在这些区间中途没有调用 $6E69 读键。[film.py](film.py) 从对应翻页提取画面和 32 个脚步声触发点。第 298 至 312 页的追赶镜头根据原盘 $89 倒计时、双方距离和地形触发。主角继续用切镜前的动作游标。守卫保留追赶期间的移动量。
- 音频测试覆盖 19 段乐曲时序、7 个效果、14 个语音版本。六位目标由原盘扬声器边沿转换。波表和 OUTX 的逐行验证只测数字播放链路，未验证真人听辨、物理音响或整局声画时序完全一致。

### 闸门、海岸与整块底色

[画面对照页](http://127.0.0.1:8784/surfaces.html)将 Apple II 彩色 HGR、改前 GT 实扫和改后 GT 实扫并列。左右键切帧。改前取自 120bc97d 构建，保存在本机 `build/karateka/floor-before/`。[surfaces.py](surfaces.py) 用这批存档和新手柄回放生成对照数据。宫殿、决战仍有动作差异，单页标出。改前存档缺失时仍可用[逐帧页](http://127.0.0.1:8784/frames.html)对照原盘和当前 GT。

- [日版 WebNES](http://127.0.0.1:8784/nes/index.html?frame=480) 来自用户提供的 `Karateka (J) [p1].zip`。运行 `python -I games/karateka/nes.py`，由仓库本地 WebNES 加载核过摘要的 40,976 字节卡带。第 75 至 79 帧送开始键，从第 320 帧送右方向。第 480 帧能看到日版整色地面和短投影，开场天空没有雪峰。此页静音，只用作画面参考。
- [scenery.py](scenery.py) 将原盘的混色图案映射到 GT 六位色。海面和内殿取深蓝，山崖平台取石灰色，闸门取赭色。按 160×120 重画雪峰轮廓、积雪分叉、栏杆、檐口、木柱和海岸岩角。天空、下层岩角使用 videoTable 水平偏移。人物区每帧恢复旧底图。脚下的部分透明图块逐像素保留地色，黑色投影分开画。实扫第 9 帧 (`build/karateka/floor-mixed-2-9.png`)、第 14 帧 (`build/karateka/floor-mixed-2-14.png`)、第 29 帧 (`build/karateka/floor-mixed-2-29.png`)。
- [film.py](film.py) 对片头、爬崖、追逐、守卫进场及内殿过场分开处理色带。山崖第一张翻页有 18 行杂色，从下一页取对应行修补，会影响这一帧的局部细节。原盘帧、HGR 和扬声器事件均保持原样。每个片段先导出独立的六位色目标，再将其编码到 SD。验收分别记录原盘像素差异、GT 实扫与目标差异。
- [sprite_art.py](sprite_art.py) 处理 27 张姿势和机关图。按上下完整轮廓补出决战人物两腿间的空隙，修正行走两步时橙蓝反相。去掉公主精灵中原画面自带的地面。门楣由背景画，活动区负责门身。闸门尖端移入 44 行内。[audit_atlas.py](audit_atlas.py) 核验 527 个单元的边界、重画像素数和内容摘要。主角 (`build/karateka/pose-sheet-0.png`)、守卫一 (`build/karateka/pose-sheet-120.png`)、守卫二 (`build/karateka/pose-sheet-240.png`)、守卫三和决战 (`build/karateka/pose-sheet-360.png`)、飞鹰、机关和公主 (`build/karateka/pose-sheet-480.png`)。图形清单 (`build/karateka/atlas-audit.json`)。
- [surface_check.py](surface_check.py) 检查每次有效刷新，重复图像复用分析结果。在血条以外检查横竖两个方向、周期 2 至 8 点、宽度至少 24 点且有三次以上交替的规则双色纹。另外逐个实战提交检查地面中央 62×8 区域，并逐像素核验山崖第 9 至 22 帧 (`build/karateka/coast-pan.png`)从海平线到下层岩角的海面轮廓。第 9 帧水域共 2,258 点，全部为深蓝 `#0055AA`。海平线下方 52×31 点内，相邻行同列的颜色变化从旧版 1,194 处降为 0。闸门实物的竖栅栏会触发周期检测，按位置及黑白像素模板单独识别，遮掉栅栏后复查该帧。检查不覆盖全部窄纹、斜线、遮挡或美术细节，需结合放大画面。
- 双机页「手动闸门」提供第 3、245、1214 和 1230 页四个接手点。[gate_saves.mjs](gate_saves.mjs) 从原盘重放并验证每张 HGR 和周期，GT 从标准 ROM 开机用串口手柄逐步运行。存档包含两台机器的 CPU、内存和卡状态。恢复时核验程序、ROM、卡及存档摘要。入口从右侧裁剪守卫，飞鹰与守卫同帧更新，命中闪光在人物之后画。守卫入场 (`build/karateka/ground-gate-9.png`)、落闸后 (`build/karateka/ground-gate-1235.png`)。
- [gate_check.mjs](gate_check.mjs) 在四处分别另送 9、10、14、67 次手动输入。含四个初态共 104 页，每页核验 29 个值。强行冲门时第 1232 页置飞鹰撤退标记，第 1233 页落闸发声，第 1297 页升至顶部触发死亡音乐。通关路线与这些分支分开记录。

### 2026-12-23 原盘行为与实战衔接

- 一次冷启动录像 (`build/karateka/apple-export/browser/movie.mp4`) 有 8,929 次翻页、138,174 次扬声器翻转。原始档按翻页保存寄存器、内存、HGR 和时钟。逐页时间和状态 (`build/karateka/apple-export/browser/frames.csv`)与扬声器音轨 (`build/karateka/apple-export/browser/speaker.wav`)共用 1,023,000 Hz 周期计数。原始录制在决战第 376 页主角阵亡，随后重新开局。胜利和结尾的参考来自原来就有的决战通关记录 (`build/karateka/apple-export/chapter5/movie.mp4`)，两份素材分开保留。
- 原盘上岸片段 (`build/karateka/apple-export/browser/coast.mp4`)中，片头演示第 350 页和正式开局第 8 页分别触发同一段上岸音乐。两次各 4,127 次扬声器翻转，逐周期一致。演示先自动前进，实战读到向右键后才开始跑。原盘在第 14、18、22、26、27 页发出脚步声，切换架势时第 31 页才出现第一声喊叫。音乐结束时没有单独的语音指令。
- GT 直接从月下塔楼、反派和公主的过场接到实战爬崖。原盘第 345 至 511 页的预录演示由可操作场景和自动输入接替。只保留塔楼的一次同主题音乐调用。原盘换景用的短脉冲（$0C4C）保留时长，输出置于静音中点。团聚之后片尾曲演奏一次，自动返回红色标题。原盘结尾会重复片尾曲。
- [爬崖画面](climb_art.py)与战斗共用背景、角色空间和血量三角。每次仅在隐藏缓冲区更新 32×44 点，最后一帧直接成为第一张实战画面。验收逐刷新检查 14 个宽度按 1、2、3、2、1 变化的红色三角。片尾的 [21 页团聚画面](reunion_art.py)采用五种姿势，保留内殿的台阶、柱子和地平线。第一张拥抱画面在高地址内存中解码，旧画面保持到新画面完整。
- 自动演示的前三段使用 3 位按键编号和 5 位重复次数压缩原盘键盘输入。空拍和方向、架势、攻击都保留。决战根据对手距离选择按键。输入经过与手动游戏相同的角色、镜头、生命值和命中逻辑。GT 与原盘的对照以各自时钟、相同动作状态为准，保留未配对帧。
- 主机逻辑测试按次核对山崖 1,955 个动作各 68 字节、城门 1,231 个动作各 84 字节、宫殿和飞鹰 977 个动作各 66 字节。另列宫殿的内部差异，命中标记 $41 有 3 处，指令锁存 $46 有 9 处。不能据此声称已还原全部内存。

### 只采集实际网页输出

另起 `python -I games/karateka/capture_browser.py --fast` 后，使用专用 [浏览器采集入口](http://127.0.0.1:8793/gt/index_128k.html?gt1=karateka-sd.gt1)。该端口将游戏提交的音频缓冲发送到浏览器 OfflineAudioContext，将 Canvas 的实际像素无损保存到本机。默认游戏入口不加载采集脚本。端口 8793 每次按 768 个样本消费，记录设备时钟与浏览器经过时间，不能用离线时钟声称墙钟实时运行。声音核对使用原始 Float32 数据，录像里的 AAC 仅供观看。

以录制目录名末尾的八位编号作为会话号。以下工具只读已录素材，检查触发、时长、声音间隙、首喊、逐像素扫描输出和回到标题的时刻。完整声音校验只在第一首曲子处对齐一次。Canvas 只上传变化帧，重复帧按 RGB 引脚记录的显示时长核验。

```powershell
python -I games/karateka/check_browser_pcm.py $wave --mode demo --exact
python -I games/karateka/check_browser_video.py --session $session
python -I games/karateka/check_browser_route.py $wave verified
python -I games/karateka/check_canvas_route.py $session --workers 2
python -I games/karateka/check_original_sound.py $session --full
python -I games/karateka/export_demo.py $session --coast
python -I games/karateka/export_demo.py $session
```

这里的 `$wave` 是该会话目录内的 `audio.wav`。原始 WAV、首喊、采样文本、比较 CSV、视频和所有录制保存在本机 `build/karateka/`。播放器、浏览器和实体机的实际耗时需分别报告。

### 2026-12-23 GT 全程演示与逐页对拍

构建 GT1 `8303a5af9b64c444e786df2b4db74762077ae25514ed7ae742179a1364ee94dc`，SD `20d86821485d14ce9dd10afd79f3a30d5ac1f2e802ef46d4feae6e4d1876e284`。网页和扫描记录使用相同的标准 ROM `3b3be025f31b1e9158d61b37ef7393e4fcd536f43ce89e707823c307e43c1e59`。下列读档命令接上节，以原盘存档、GT 网页会话和同一构建的物理扫描记录为输入，不启动 Apple II。

```powershell
$session = 'f205b3f1'
python -I games/karateka/check_recording.py
python -I games/karateka/check_browser_calls.py $session
python -I games/karateka/compare_scenes.py --session $session
python -I games/karateka/export_comparison.py $session
```

- GT 无输入全程 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/demo.mp4`)和开场原声片段 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/coast.mp4`)来自浏览器 Canvas 与同一次离线 Web Audio 录制。左右同屏 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/side-by-side.mp4`)沿用右侧 GT 的声音和时间。左侧按页号展示原盘存档，塔楼取已存 HGR 快照，最终决战切换到单独的通关存档。各次切换的页号、来源、原始秒数、GT 刷新号及画面序号见同屏索引 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/side-by-side.csv`)。
- 片头与上岸 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/coast-comparison.png`)、山崖到飞鹰 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/campaign-comparison.png`)、决战与团聚 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/ending-comparison.png`)共 24 组。右边静态图取每行组的亮行，视频保留 Mode 2 暗行。与原盘相比，GT 有不同的取景、人物比例、颜色、文字和门廊细节。宫殿入口缺少原盘左侧完整斜阶，飞鹰受击效果也有差别。
- 首战从原盘曲目 $1040 开始，时长 5.066 秒。键盘记录在 173.639 秒首次送右键，此后送空格换架势。178.938 秒第 31 页喊叫，209.761 秒第 154 页才响起下一段胜利音乐。GT 第 469 张 Canvas 从 87.072 秒保持到 97.376 秒，中途没有重新载图。第 492 张 Canvas 出现首喊，102.747 秒起持续 352.67 毫秒。原盘和 GT 时刻 (`build/karateka/browser-audio/20261223-044416-offline-f205b3f1-audio/original-timing.json`)、实际首喊 WAV (`build/karateka/browser-audio/20261223-044416-offline-f205b3f1-audio/first-shout.wav`)、[逐次语音测量](verification/calls.csv)、[逐项声音核对](verification/cue-pairs.csv)。
- Preview 1 的[引脚验收](verification/verified-report.json)覆盖全程不按键、故事后松手、全程串行按键三条路线。分别运行 65,455、63,004、62,698 次刷新，各 4,412 次动作及 18 场遭遇。手柄路线关闭自动控制。三条路线动作相同，战斗画面只相差 DEMO PLAY。全程不按键时记录的 11 次非动作画面均为第 14 与 15 次动作之间完整的城楼门柱过渡，已另验人物和门柱。
- [时间比较](verification/verified-cadence.json)按 6.25 MHz 与 1.023 MHz 时钟计算。GT 战斗及行进阶段合计每秒更新 4.58 次，交战期间 5.22 次。可比较动作间隔含音频的总时长比原盘分别高 2.374%、2.866%、2.685%。宫殿第 292 至 304 页的动作分类不同，人物状态相符。决战到拥抱前 GT 使用 249 个动作，原盘通关存档使用 1,096 个。并列视频对决战前段按动作序号展示，到最后一击切至原盘第 1,049 页，走向公主按相对进度展示。
- 浏览器声音 (`build/karateka/browser-audio/20261223-044416-offline-f205b3f1-audio/route-verified.json`)从第一首曲子只对齐一次，向后连续检查 50,166,043 个采样。共 36 次音乐、1,461 次效果、66 次语音类样本（含鹰叫）。1,559 次有声输出、4 次主动静音均与 GT 引脚一致。音频时钟没有断点，事件外没有额外脉冲。语音频段 250 至 3,400 Hz，逐次对原盘样本测得相关系数 0.970872 至 0.992474。采集端不接真实音频设备，此结果只反映数字信号。
- 上岸到飞鹰战共有 1,466 个已翻页的声音事件，另有两个在场景首次翻页前，顺序与原盘一致。原盘冷启动的扬声器时序同构建素材相比，27 次音乐中有 26 次存在边沿偏移，最大为 872 个 Apple II 周期，约 0.852 毫秒。GT 使用波表重放，音频波形仍有差异。
- 网页画面报告 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/route.json`)记录从首次标题到再次显示标题的 65,387 次 GT 刷新，5,052 次变化的每个 Canvas 像素与扫描结果一致。没有多帧、缺帧或光栅错误。全程包括 42 段黑屏，分布在文字间隔和场景装载处，爬崖前占 0.896 秒。自爬崖开始至首喊没有黑屏。对拍视频保留这些时段。
- 实时检查**未通过**。5,051 个相邻变化间隔里有 4,692 个按浏览器墙钟测量时偏离超过一次 GT 刷新，726 个偏长、3,966 个偏短。离线采样时钟对应的时长偏差最大为 15.584 毫秒。首次标题至再次返回的浏览器耗时 1,081.366 秒，Web Audio 时钟经过 1,090.128 秒。录像 (`build/karateka/browser-video/20261223-044416-offline-f205b3f1/demo-timing.json`)保留返回后的 1.5 秒，总长 18 分 11.628 秒。录制使用离线音频消费时钟，无法据此认定正常播放无卡顿。

录像从红色标题计时，下面的时间可直接定位到相应画面。

| 时间 | 核对位置 | 网页画面序号 |
| --- | --- | --- |
| 00:44.992 | 月下塔楼 | 367 |
| 00:49.696 | 反派与公主 | 369 |
| 01:24.080 | 爬崖第一帧 | 462 |
| 01:25.312 | 上岸站定，曲子在 01:25.399 开始 | 469 |
| 01:35.616 | 自动接手后的第一步 | 470 |
| 01:40.912 | 切换架势，01:40.987 首喊 | 492 |
| 07:47.984 | 城门过场 | 2536 |
| 12:21.712 | 宫殿过场 | 3829 |
| 16:23.136 | 飞鹰 | 4775 |
| 16:37.168 | 决战开始 | 4818 |
| 17:17.904 | 最后一击 | 5007 |
| 17:34.464 | 团聚第一帧 | 5054 |
| 17:50.320 | 片尾 | 5064 |
| 18:10.128 | 返回标题 | 5066 |
