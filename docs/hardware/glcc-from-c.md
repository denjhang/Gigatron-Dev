# 为什么画背景能把函数擦掉？从一段 C 读懂 GLCC

如果只记一件事：**Gigatron 把像素、程序和变量都放在 RAM 里。链接器安排程序落在哪里，画图代码决定要改哪里。两边必须约定好。** 下面先不碰 ROM 源码，只改一次链接参数，看一个函数如何搬家。

本文针对本项目 GLCC 2.6.37、DEV7 和默认 160×120 显示。想查旧精灵实验或对比 ROM，接着读 [128K7 与 ROMvX0：画一个会移动的精灵](../graphics/128k7-vs-vx0.md)。

## 1. 一个七字节的函数应该放在哪里？

```c
#include <gigatron/sys.h>
int plus_one(int x) { return x+1; }
void shift(void) { videoTable[1] = 3; }
int main(void) { shift(); return plus_one(2); }
```

`plus_one` 只做加一，`shift` 改变显示的水平起点。程序只是链接实验，不包含铺背景或持续演示循环。先编译一次得到 `lesson.s`，再把**同一份** `lesson.s` 链接两次。两次都用 `-rom=dev7 --no-runtime-bss`，只换布局。以下是本机读到的函数起点，末尾有复现方法。

| 布局 | `plus_one` | `shift` | `main` |
|---|---:|---:|---:|
| `-map=64k` | `0x08A0` | `0x08A7` | `0x08AF` |
| `-map=64k,./game.ovl` | `0x0227` | `0x022E` | `0x0236` |

从两个 GT1 按加载地址取出 `plus_one`，都是 `75 59 01 99 A0 63 FF`。**内容没变，住址变了。** 这些地址是本例结果，不是以后能写死的函数地址。

为什么要搬？`0x` 表示十六进制，`0x100` 是十进制 256，也就是一页。标准画面从 `0x0800` 开始，一行占一页，通常只显示前 160 字节。第一行的 `0x08A0` 恰好是第一个通常看不见的字节：

```text
第一行：0800 ── 089F │ 08A0 ── 08B3 │ 08B4 ── 08FF
列号：     0 … 159   │  160 … 179   │  180 … 255
通常：    可见像素    │       行尾空隙，共 96 字节
游戏：    可见像素    │  扩展背景    │  也从链接器中保留
第二行：0900 开始；不是 08A0 开始。
```

[Block Shooter 的 `bg()`](../../games/block-shooter/src/main.c#L161) 每次从 `j` 起填 10 列，最后一次 `j=170`，实际写到 179。若把上面默认布局的小程序原样放到这种画布上，画背景会把 `plus_one` 的七个字节全部改成颜色。CPU 无法分辨这是画图还是改程序。**链接成功不代表运行时没有互相覆盖。** 真实游戏已经使用自己的布局避开这里。

## 2. Python 在哪里运行？

在开发电脑上。把流程拆成两台机器看：

```text
开发电脑（Windows）
  scripts/build.py          准备输入、选择目标、整理产物
  glcc（Python）            根据 ROM 选参数，启动 lcc.exe
  lcc.exe                   组织下面几步
    cpp.exe                 展开 #include、#define
    rcc.exe                 把 C 翻成 vCPU 汇编生成脚本（-S 可留下 .s）
    glink（Python）         读布局、库和 .s/.o，分配地址、汇编、写出 GT1
                                 │
                                 ▼
Gigatron 或模拟器               加载 GT1 的各段到 RAM，跳到入口
  ROM 中的原生程序            安排视频和音频，在可用时间片解释 vCPU 字节码
```

**GLCC 确实是编译器工具链。** `glcc` 是入口，真正分析 C 并生成目标代码的是本机程序 `rcc.exe`。这里的 `.s` 和通常由该后端产生的 `.o` 可以是 Python 语法文本，不是 PC 的机器码。`glink` 既是汇编器也是链接器：地址确定前，可能需要多遍计算一段代码的长度、分支和落点。因此用 Python 函数描述“如何生成这段指令”很方便。只对可信来源的 `.s`、`.o`、库和布局脚本运行工具链。

`GT1` 里没有 Python 解释器。它主要是“装到哪个地址、装多少字节、字节内容”，最后指定启动入口。项目的游戏和音乐 GT1 入口都是 `0x0200`，那里先进入启动代码，不等于 C 的 `main` 地址。文件大小也不等于运行时的 RAM 占用，文件有段头，运行还需要栈、工作区等。

还有另一类 Python：`Core/dev.asm.py` 生成的是 **TTL 处理器直接执行的 ROM 指令**。平常编译游戏不需要重做 ROM。两个地方都看到 `def`，不表示它们输出同一种指令。

## 3. 怎样逐行读 `.s`？

先认三个名字：`vAC` 是 vCPU 的运算暂存器（累加器），`vLR` 保存返回位置，`R8` 是这个 C 调用约定下传入第一个 `int` 参数的位置。它们是虚拟机的约定，不是主板上三颗独立芯片。

下面是上例 `-S` 的实际输出节选：

```python
def code0():
    label('plus_one');
    PUSH();
    LDI(1);ADDW(R8);
    label('.7');
    tryhop(2);POP();RET()
```

| 写法 | 在哪时发生 | 怎么读 |
|---|---|---|
| `def code0()`、`label('plus_one')` | 电脑上汇编时 | 描述一段代码，并给首地址取名；目标机不会运行 `def` |
| `PUSH()` | 目标机执行生成的指令时 | 保存返回链接 `vLR`，不是把全部寄存器压栈 |
| `LDI(1)` | 同上 | 把立即数 1 放入 `vAC` |
| `ADDW(R8)` | 同上 | 把 `R8` 中的 16 位参数加到 `vAC`；此例 `1 + 2 = 3` |
| `label('.7')`、`tryhop(2)` | 汇编时 | 标记局部位置，检查余下两字节是否放得下，必要时安排跳转；不是每次都多执行一条跳转 |
| `POP();RET()` | 目标机 | 恢复返回链接并返回；本例整数结果留在 `vAC` |

分号只是在同一行写了多条 Python 语句。再看 `shift` 的关键一行：

```python
LDWI(v('videoTable')+1);POKEQ(3);
```

`v('videoTable')` 在生成代码时解析成 `0x0100`，加一得到 `0x0101`；程序运行时把这个地址装入 `vAC`，再往该地址写一个值为 3 的字节。改的是行表，不是把 19,200 个像素复制一遍。详见[行表与滚动](../graphics/README.md)。

### `if args.cpu` 和真正的运行时判断

[声音引擎的延时处理](../../sdk/audio/sound.s#L219) 正好有两种不同的“如果”：

```python
LDW('_midi.cmd');SUBI(0x80);_BGE('.xcmd')
if args.cpu >= 7:
    LD('_midi.cmd');ADDV('_midi.t')
else:
    LD('_midi.cmd');ADDW('_midi.t');STW('_midi.t')
```

- `if args.cpu >= 7` 在电脑上决定生成哪一串指令。DEV7 不会在每次播放时重新判断 CPU 版本。
- `_BGE('.xcmd')` 生成目标机的条件分支。播放时才知道当前字节是延时还是其他事件。`LD` 取一个字节，`LDW` 取一个字，`STW` 写回一个字。
- 你加的 `W(4,72,109,3)` 是**音乐数据** `B3 48 6D 03`。vCPU 跑 [sound.s 的解释器](../../sdk/audio/sound.s#L178) 读这些字节，改第四声道的 `0x04FA`、`0x04FB` 和频率。它不是新 CPU 操作码，扩展音乐协议通常不必改 ROM。

### 我想自己写一点汇编，能嵌进 C 吗？

这版 GLCC 不用 GCC 的 `asm("...")` / `__asm__` 语法。最小练习是 **C 声明函数，单独的 `.s` 导出同名符号**。`__quickcall` 是调用约定，不是把函数体插进 C 的开关。

`ask.c`：

```c
extern int answer(void);
int main(void) { return answer(); }
```

`answer.s`：

```python
def code_answer():
    nohop()
    label('answer')
    LDI(42)
    RET()

module(name='answer.s',
       code=[('EXPORT', 'answer'),
             ('CODE', 'answer', code_answer)])
```

`EXPORT` 让其他文件能找到 `answer`，`CODE` 把名字和代码生成函数配对。`nohop()` 用于这段短小、不能在内部随意插入跨段跳转的代码。本例不再调用其他函数，不改 `vLR`，只装入返回值并返回。按 `glcc -rom=dev7 -map=64k --no-runtime-bss -o ask.gt1 ask.c answer.s` 链接，实测 `answer` 是 `59 2A FF` 三字节。它只返回数值，不会在屏幕打印 42。涉及嵌套调用、参数、栈或中断时，先让 `-S` 翻译一个同签名的 C 函数作参照，不要机械照搬这个叶子函数。

## 4. 三个容易混为一谈的“映射”

| 你问的问题 | 看哪里 | 本项目的例子 |
|---|---|---|
| 这个地址在系统里有什么用途？ | ROM 接口约定 | `0x0009` 是 `videoY`，`0x000E` 是 `frameCount`，`0x0100` 是 `videoTable` 起点 |
| 链接器能把函数、变量、堆放到哪里？ | `-map` 和 `.ovl` | 游戏禁止链接器占用整段显存；播放器允许用行尾空隙 |
| CPU 这一次访问的实际是哪块 RAM？ | 板卡银行选择、ROM 显示时序 | 逻辑地址 `0x8123` 可以对应不同物理银行的第 `0x123` 字节 |

`-rom=dev7` 是第四件事：告诉工具链可以生成什么指令、遵守哪套寄存器和调用约定。**选 ROM 目标不会给模拟器刷 ROM，选布局也不会凭空增加 RAM。** 普通 C 程序也要布局，只是在有操作系统的电脑上，大多由默认链接脚本和装载器替你处理。这里也有默认布局，不必每写一个 C 文件都手写 `.ovl`。

### 读懂一行 Overlay

[播放器 music.ovl](../../examples/music-player/music.ovl) 的第一项：

```python
(0x0060, 0x08a0, 0x0100, 0x80a0, 0)
#  长度     起点     步长    起点上限  禁用标记
```

从 `0x08A0` 开始，每次取 `0x60`（96）字节；下一个起点加 `0x100`；起点达到 `0x80A0` 就停止。因此得到 `08A0–08FF`、`09A0–09FF`，直到 `7FA0–7FFF`，共 120 个小块。**11,520 个零散字节，不等于能直接放下一个连续 11,520 字节的数组。**

[游戏 game.ovl](../../games/block-shooter/game.ovl) 则写：

```python
(0x7800, 0x0800, None, None, 7)
```

一次取长度 `0x7800`，即 `[0x0800, 0x8000)`，左端包含、右端不包含。`7 = 1 + 2 + 4` 表示禁止放代码、数据、堆。它只约束链接器，不会阻止 CPU 画图。类似地，`0x0200` 起长度 `0xFA` 最后可用的是 `0x02F9`，后六个字节留给声道；`0x8240 + 0x7DBC = 0xFFFC`，最后是 `0xFFFB`。初始栈指针为 `0xFFFC`，栈向下增长，还得给它留余量。以数值为准，不要把注释的右端都当作包含。

### 现有产物给出的证据

按 GT1 每个加载段的地址和长度，统计不重复的目标字节。列号 `160–179` 是行尾的子集，两列不可相加。

| 已有 GT1 | 加载字节数 | 位于默认行尾 `160–255` | 其中落在游戏扩展区 `160–179` |
|---|---:|---:|---:|
| `Block-Shooter.gt1` | 19,216 | 0 | 0 |
| `music-chord.gt1` | 2,863 | 1,740 | 380 |
| `music-bwv883f1701.gt1` | 19,296 | 1,711 | 380 |

这是三份独立程序的布局对比，不是说现在已经互相覆盖了。集成 BGM 要按游戏布局重新链接，再检查[时钟、声道和计时器冲突](../audio/sound-engine.md)，不能拼两个 GT1。

## 5. 128 KiB 为什么还用 `-map=64k`？

一个 16 位地址能表示 65,536 个位置。128 KiB RAM 有 131,072 个字节，相当于四个 32 KiB 银行。按本项目[模拟器选择银行](../../emulator/runjs/resources/gigatron.js#L167)与[普通 RAM 读取](../../emulator/runjs/resources/gigatron.js#L264)的逻辑：

```text
CPU 看到的地址          对应物理 RAM（普通 RAM 访问，不含 SPI）
0000–7FFF               固定 bank 0
8000–FFFF               选 bank 0 / 1 / 2 / 3 中的一个
```

例如选 bank 1，`0x8123` 指向物理 `0x08123`；选 bank 2，同一指针指向 `0x10123`；选 bank 0，则和低端 `0x0123` 是同一字节。切换银行不复制内存，变的是地址背后的那一块。因此，若程序、栈或 vIRQ 曲谱指针也在高区，切换后下一次取指、返回或读音符都可能出错。

当前 `-map=64k` 已能使用高 32 KiB 窗口。另一套 `map128k/map.py` 的思路是：依靠适配的 ROM 或板卡，显示访问 bank 1，vCPU 访问 bank 2，把原来被显存占住的逻辑地址还给程序。它不是让 C 指针突然变成 17 位，也不会自动重写 `makew(8+y,x)` 或让 CPU 的普通写入自动落到显示银行。切换前要连绘制路径、初始化、栈和中断一起验证。**ROM 文件也恰好长 131,072 字节，这和 RAM 容量是两件事。**

## 6. 在本机复现第一节

在项目根目录的 Git Bash 运行下段，依赖[已恢复的工具链](../build-guide.md)。只在新建的临时目录中工作，结束后自动清理。`-S` 保留汇编生成脚本，`-Wl-d` 让链接器报告实际放置地址。`--no-runtime-bss` 让应清零的静态区域以零字节随文件装载，不是取消初始化。

```bash
python -I - <<'PY'
from pathlib import Path
import shutil, subprocess, sys, tempfile
cc = Path('toolchain/glcc-20251127-2.6.37/lib/gigatron-lcc/glcc').resolve()
with tempfile.TemporaryDirectory() as folder:
    work = Path(folder)
    shutil.copyfile('games/block-shooter/game.ovl', work / 'game.ovl')
    (work / 'lesson.c').write_text('''#include <gigatron/sys.h>
int plus_one(int x) { return x+1; }
void shift(void) { videoTable[1] = 3; }
int main(void) { shift(); return plus_one(2); }
''', encoding='ascii')
    def run(output, *args):
        r = subprocess.run([sys.executable, '-B', cc, '-rom=dev7',
                            '--no-runtime-bss', *args], cwd=work,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = r.stdout.decode(errors='replace')
        if r.returncode or not (work / output).is_file():
            raise SystemExit(log or 'missing ' + output)
        return log
    run('lesson.s', '-map=64k', '-S', 'lesson.c')
    print((work / 'lesson.s').read_text())
    for layout, out in [('64k', 'normal.gt1'), ('64k,./game.ovl', 'game.gt1')]:
        log = run(out, '-map=' + layout, '-o', out, '-Wl-d', 'lesson.s')
        for line in log.splitlines():
            if 'assembling code fragment' in line and any(
                    "'" + f + "'" in line for f in ('plus_one', 'shift', 'main')):
                print(layout, line)
PY
```

查实现时，从本机工具链 `lib/gigatron-lcc/` 下的 `glcc`、`glink.py`、`map64k/map.py`、`map128k/map.py`、`roms.json`、`interface.json` 入手。`-map` 用来**选择**布局；若想看布局报告，`glink` 另有 `--fragments` 和 `--symbols`。正式构建仍用 [scripts/build.py](../../scripts/build.py#L81)。
