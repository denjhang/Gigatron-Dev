# Windows 构建与恢复

以下为 Git Bash 命令，工作目录是仓库根。使用 Windows Python 3.10+、`py -3`（GLCC 的 glink.cmd 调用）、GLCC 2.6.37 本机快照。桌面工具用 MSYS2 UCRT64 GCC、SDL2、FreeType 和 CMake/Ninja。避免拿 PATH 里老 Symbian 的 g++ 或 make 编译。

## 1. 恢复和验明本地资源

本机已准备好。新检出时给出旧档案根目录，一次性复制白名单；不是整个工作区。仅使用可信的原始工具链。

```sh
python -I scripts/restore.py 'X:/path/to/Reference_Project/Gigatron'
python -I scripts/restore.py
```

无参数只校验。129 项全部匹配是本机完整环境；缺个别旧曲不影响构建游戏。脚本不覆盖已有文件。`scripts/local-inputs.tsv` 还可用来单独找回某个工具。Git 备份不包含 `.local`、`toolchain` 的工具和 ROM 输入，应另行备份原档案。只需 GLCC 时见 [工具链](../toolchain/README.md)。

## 2. 游戏、演示音乐和回归

```sh
python -I scripts/build.py game
python -I scripts/build.py music
python -I scripts/build.py scrolling
python -I tests/verify.py
```

产物在 `build/`。编译使用相对文件名和临时目录，规避旧 GLCC 把 Windows 路径写入 Python 汇编字符串的问题。Windows 的 `os.execv` 可能在 lcc 完成前返回，脚本等待子进程关闭输出管道，再检查生成文件。测试在重新构建时会更新对应的 **build 产物**，不写源文件。

## 3. 本机桌面工具

```sh
export PATH="/d/msys64/ucrt64/bin:/d/msys64/mingw64/bin:$PATH"
cmake -S tools/midi-converter -B build/midi-converter -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=D:/msys64/ucrt64/bin/g++.exe
cmake --build build/midi-converter -j 4
cmake -S tools/tracker -B build/tracker -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=D:/msys64/ucrt64/bin/gcc.exe -DCMAKE_CXX_COMPILER=D:/msys64/ucrt64/bin/g++.exe
cmake --build build/tracker -j 4
```

编译器与依赖必须同一 ABI。MIDI 转换器静态链接 MinGW 运行库，避免 `0xC0000005`（本机 PATH 混用时曾出现）。Tracker 仍动态依赖 UCRT64 的 DLL；用 `tools/tracker/run.cmd` 从 `build/` 启动，便于定位曲库。换安装位置时修改上面命令并设置 `UCRT64_ROOT`。不要复制无关 DLL 到系统目录。

精灵编辑器图标保留在 `.local/icons/`，原 Makefile 作为参考，实际用以下命令：

```sh
mkdir -p build/sprite-editor
windres -I .local -i tools/sprite-editor/gtb_sprite_editor.rc -o build/sprite-editor/editor.o
g++ -std=c++11 -O2 -DUNICODE -D_UNICODE -D_WIN32_IE=0x0600 -mwindows -municode tools/sprite-editor/gtb_sprite_editor.cpp build/sprite-editor/editor.o -lcomctl32 -lcomdlg32 -lgdi32 -luser32 -lkernel32 -o build/sprite-editor/gtb_sprite_editor.exe
```

## 4. 复现归档音乐

```sh
python -I scripts/build.py music --song .local/music/bwv883f1701.gbas.c
python -I scripts/build.py music --song .local/music/bwv881p.mid --time 5 --piano-accuracy 5
python -I tests/verify.py --archive
```

**最后两项 5 不同**：前者限制秒数，后者是 `Instrument_0` 的宏频率。保留的默认 INI 是 10 Hz，直接转会得到 3714 字节；临时改成 5 Hz 后 235 条 GBAS 定时/音符命令与旧件一致，GT1 恢复为 3503 字节。此参数由对照试验确定，并非找到了一份原始 5 Hz INI。也可以用 `--song .local/music/bwv881p.gbas` 跳过 C++ 阶段。新脚本不会移动原 MIDI、修改模板或改写原 INI。曲名用 C 标识符，仅使用可信的生成数据。

## 5. ROM 与模拟器

```sh
python -I rom/rebuild.py
python -I emulator/runjs/assemble.py
```

日常用根目录的 `simulate.cmd` 指向保留的原包，**不会**加载刚编辑的开发版。要测试 H5 修改或重建 ROM 请按 [ROM 与模拟器恢复](hardware/rom128k7.md) 运行开发目录。组装会重建开发版 SD，先另存自己的改动。
