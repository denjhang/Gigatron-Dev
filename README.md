# GT 功夫 · Yie Ar Kung-Fu

**Gigatron 128K7**　·　[下载双版本 GT1 和源码包](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.1/GT-Kung-Fu-128K7-2026.12.20-preview.1.zip)　·　[浏览游戏源码](games/kungfu/)　·　[查看帧率对比](#视频模式与实测帧率)

从王师傅的长棍到 Mu 的飞扑，五场对战之间穿插一轮打扇子。每打完五关，Lee 都会飞身踢响擂台中央的锣。本分支以 NES 日版《Yie Ar Kung-Fu》Rev 1.4 为移植参考。

## Mode 1 游戏截图

以下 8 张图取自 **Mode 1 自动演示**，直接保存网页模拟器的 640 × 480 VGA 输出，保留原始扫描线。点击图片可查看原尺寸。网页试玩默认使用更流畅的 Mode 2。

| 标题画面 | 第一关 · 飞踢迎战 Wang |
| :---: | :---: |
| ![Gigatron 功夫标题](games/kungfu/screenshots/title.png) | ![Lee 飞踢 Wang](games/kungfu/screenshots/wang.png) |
| **第二关 · Tao 喷火** | **第三关 · 低踢拦截 Chen 的锁链** |
| ![火球飞向 Lee](games/kungfu/screenshots/tao.png) | ![Lee 出腿迎击锁链](games/kungfu/screenshots/chen.png) |
| **奖励关 · 高踢打扇子** | **第四关 · Lang 投掷飞镖** |
| ![奖励关迎击飞来的武器](games/kungfu/screenshots/bonus.png) | ![Lang 投出飞镖](games/kungfu/screenshots/lang.png) |
| **第五关 · 起跳迎战 Mu** | **每五关 · 飞身踢锣** |
| ![Lee 在 Mu 面前起跳](games/kungfu/screenshots/mu.png) | ![击败 Mu 后跃起踢锣](games/kungfu/screenshots/gong.png) |

## 下载与试玩

- [kungfu.gt1 · Mode 2](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.1/kungfu.gt1) 是默认游玩版。[打开本机网页模拟器](http://127.0.0.1:8767/?gt1=kungfu.gt1&watch=1&sd=0) 需要先启动下文的本地服务。
- [kungfu-mode1.gt1 · Mode 1](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.1/kungfu-mode1.gt1) 是上图使用的版本，适合想看更亮画面的玩家。构建后可[在本机网页模拟器查看 Mode 1](http://127.0.0.1:8767/?gt1=kungfu-m1.gt1&watch=1&sd=0)。
- [完整发布包](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.1/GT-Kung-Fu-128K7-2026.12.20-preview.1.zip) 解压后，根目录有这两个 GT1。[游戏逻辑](games/kungfu/game.c)、[绘制](games/kungfu/draw.s)、[音频](games/kungfu/audio.s)、素材转换和构建脚本都在 `games/kungfu/`，回归测试在 `tests/`，两版五关演示和 Mode 2 十分钟手柄测试的原始统计在 `reports/`。另可下载 [SHA-256 校验清单](https://github.com/denjhang/Gigatron-Dev/releases/download/kungfu-2026.12.20-preview.1/SHA256SUMS.txt)。

**想看无伤演示，停在标题画面约 5 秒。** Lee 会主动退步、下蹲和起跳，轮换拳脚与飞踢，对 Tao、Chen、Lang 各拦下三次远程攻击，奖励关十件武器全中。按手柄键可退出。演示每轮采用同一套编排，手动游玩时对手仍按正常随机节奏出招。

## 视频模式与实测帧率

**推荐用 Mode 2 游玩。** 本分支以 Mode 2 的 30 fps 动作更新为主要优化目标。Mode 1 另做了绘制优化，画面更亮，但武器密集时更新更慢。两种模式各有一份 GT1，载入时选择，游戏菜单内无法切换。

| 同一套五关自动演示，含奖励关 | Mode 2 · 默认 | Mode 1 · 实验版 |
| :--- | ---: | ---: |
| 每 4 条扫描线中的亮线数 | 2 | 3 |
| VGA 输出刷新率 | 59.98 Hz | 59.98 Hz |
| 动作更新预算（实际逻辑步数折半） | 29.93 次/秒 | 29.70 次/秒 |
| **排除命中定格后的画面变化率** | **29.68 fps** | **23.43 fps** |
| 全部活动段，含命中定格 | 21.79 fps | 20.01 fps |
| 仅五场对战，含命中定格 | 21.30 fps | 20.90 fps |
| 仅奖励关 | 24.70 fps | 14.71 fps |
| 最大逻辑积压 | 13 拍 | 46 拍 |

**怎样看这些数字？** 两版的显示器都以约 60 Hz 刷新。手柄和战斗逻辑按约 60 拍/秒推进，通常每两拍更新一次人物动作。表中 fps 直接比较相邻两次 VGA 输出的擂台区域，人物、兵器、浮字或火花有任何像素变化就计一帧。站立和命中定格会拉低读数，独立移动的武器又可能把读数推到 30 以上。两版都无法保证每秒有 30 张不同的画面。

**为什么 Mode 1 更亮却更慢？** 两版的游戏像素网格相同。Mode 1 每组多显示一条亮线，留给 CPU 合成人物和搬运画面的时间更少。打扇子时最容易看出差别。Mode 3 只在启动黑屏搬运图集时使用，没有可玩的帧率数据。WebNES 对照构建也使用 Mode 2。

**两版分别做了哪些优化？**

- Mode 2 把同一像素列内的半步移动合并绘制。锁链静止时复用背景，火球和飞镖移动时只更新受影响的区域。奖励关每两拍绘制一次。
- Mode 1 在绘制跟不上时仍逐拍读取手柄，合并部分腾空动作和 Mu 俯冲的连续画面，保留起跳和命中的关键动作。奖励关也会减少重绘次数。队列最多可保留 64 拍输入，Mode 2 为 32 拍。积压时操作反馈会变慢。

以上为 128K7 模拟器实测，统计范围排除了标题、开场、结算和转场。两版各采集 9,799 次刷新，均未检测到跨刷新传输、音乐中断漏拍或音效漏拍。尚未在实机上验证。

另一次 Mode 2 十分钟手柄测试从第 99 关回环至 00，再打完第 07 关。活动段每两拍折算一次更新，平均为 29.97 次/秒，擂台变化率为 31.25 fps。两次测试的输入与场景不同，详见[测试方法与开发记录](games/kungfu/README.md)。


## 运行与操作

在支持 128K7 的机器或模拟器中载入所选 GT1。若浏览器暂停声音，点击页面上的音频启用按钮。

| 键盘 | 手柄 | 操作 |
| --- | --- | --- |
| PageUp | START | 从标题开始或确认选项 |
| PageDown | SELECT | 切换菜单项 |
| ← / → | 方向键 | 行走、调整选项 |
| ↑ / ↓ | 方向键 | 跳跃、下蹲。在菜单中上下移动 |
| Delete | A | 出拳、试听或设置 |
| Insert | B | 踢腿、在空中飞踢、从设置返回 |

在标题选择 **OPTIONS** 可试听音乐和音效、开关演示或选择起始关卡。想看踢锣，可把 **STAGE** 调到 05 或 10，返回标题后按 START。击倒 Mu 后等体力结算结束，主角会自动走到锣的左侧起跳。

## 本地开发

以下命令在本分支工作树根目录执行。若使用发布包重建，可将 ZIP 解压到主仓库下的 `build/worktrees/kungfu-release/`，在包含本 README 的目录执行。请在主仓库准备本地游戏 ZIP、WebNES、128K7 模拟器 ROM 和 GLCC，并安装 Python 3、Pillow 和 Node.js 24。发布包不含原版游戏 ZIP、模拟器 ROM、WebNES 和编译器。具体路径见[功夫构建说明](games/kungfu/README.md)。运行已构建的 GT1 无需原版游戏 ZIP。

```sh
python games/kungfu/build.py
python -I games/kungfu/serve.py
```

在第二个终端执行以下检查。第五、十关测试从菜单选关，用手柄击败 Mu，检查踢锣、声音包络和下一关。第三关固定输入和实时手柄分别验证负载与过关能力。

```sh
node tests/kungfu-vga.mjs m2 options 5 win --raster
node tests/kungfu-vga.mjs m2 options 10 win --raster
node tests/kungfu-pressure.mjs --tao
node tests/kungfu-pressure.mjs --lang
node tests/kungfu-pressure.mjs --chen
node tests/kungfu-pressure.mjs --bonus
node tests/kungfu-pressure.mjs --demo
node tests/kungfu-pressure.mjs
node tests/kungfu-audio.mjs
```

另建 Mode 1、复测五关并重新采集上面的截图。Mode 1 输出到 `build/kungfu-m1.gt1`，不会覆盖网页监视的 Mode 2 程序。

```sh
python games/kungfu/build.py --mode 1
node tests/kungfu-pressure.mjs --mode1 --demo
node games/kungfu/screenshots.mjs
```

[完整开发历史](https://github.com/denjhang/Gigatron-Dev/blob/codex/kung-fu/docs/development-history.md) · [仓库原有的 PT3 播放器和下载说明](https://github.com/denjhang/Gigatron-Dev/blob/codex/kung-fu/README-PT3.md)
