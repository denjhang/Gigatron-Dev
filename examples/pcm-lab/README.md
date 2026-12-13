# ZX 数字音乐短片段实验

仅验证两份指定的 ZXAYEMUL 输入，保持 128k7s8 ROM 不变。原音乐与第三方模拟器均不在源码中。trace.c 是运行在开发机上的 Z80 端口采样器，需要链接本地 libzxtune 所用 z80ex，不能用通用 50 Hz PSG 导出替代。

## 本地复现

1. 将原始 Comet Day 与 Adventura Bipatoris 分别放在 `build/comet.ay` 和 `build/adventura.ay`。构建脚本核对 SHA-256。探针只支持这两个文件的内存布局和初始化调用。
2. 在项目根目录用与 z80ex 对象文件匹配的编译器构建探针。此处使用 MinGW 的 GCC，环境变量分别指向 z80ex 的 include 目录和本地编译的 z80ex.c.o。
3. 运行以下命令。运行过程不打开音频设备。

```powershell
gcc -O1 "-I$env:Z80EX_INCLUDE" examples/pcm-lab/trace.c $env:Z80EX_OBJECT -o build/trace.exe
python -I scripts/pcm_demo.py
node tests/pcm-replay.mjs
```

## 时序和容量

按 3.5 MHz、每拍 70000 个 T 状态对前 10 秒做端口统计。Comet Day 初始化 R7 后以 R8、R9、R10 的低四位驱动三个 DAC，共写 305530 次。Adventura Bipatoris 对偶地址端口写入 925550 次，扬声器位翻转 222152 次。前者查 AY 电平表后求和，后者取 bit 4。均对每 448 个 T 状态做时间加权平均、去直流、缩放至 6 位。时间戳采用指令起点，未建模 Spectrum 总线争用及模拟滤波。

GT 模式 2，声道 1 的 key=512，每四条扫描线前进一格。以振荡器相位最高位选择安全写入的半张表，每次 32 个样本。启动时先送一圈中点值，之后循环 51200 点。两块数据为 24064 和 27136 字节，后者置于高区。测试在每次相位变化时核对被选中的波表值，跨越循环点，并抽查 OUTX 电平数。画面是整段波形缩略图。

单字节 PCM 需要 7812.5 字节/秒，整曲应研究 Sample Tracker 样本复用、蜂鸣器事件重放或外部流式读取。当前仅是 6.5536 秒循环演示，不在 GT 上运行 Z80。
