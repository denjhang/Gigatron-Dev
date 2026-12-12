# GTBASIC 精灵编辑器 Makefile
# 适用于 Windows 环境

# 编译器设置
CC = gcc
CXX = g++
WINDRES = windres

# 编译选项
CXXFLAGS = -std=c++11 -Wall -Wextra -O2 -DUNICODE -D_UNICODE -D_WIN32_IE=0x0600
LDFLAGS = -mwindows -municode
LIBS = -lcomctl32 -lcomdlg32 -lgdi32 -luser32 -lkernel32

# 项目文件
TARGET = gtb_sprite_editor.exe
SOURCE = gtb_sprite_editor.cpp
RESOURCE = gtb_sprite_editor.rc

# 默认目标
all: $(TARGET)

# 编译资源文件
RES_OBJ = gtb_sprite_editor_res.o
$(TARGET): $(SOURCE) $(RES_OBJ)
	$(CXX) $(CXXFLAGS) $(SOURCE) $(RES_OBJ) -o $(TARGET) $(LDFLAGS) $(LIBS)

$(RES_OBJ): $(RESOURCE)
	$(WINDRES) -i $(RESOURCE) -o $(RES_OBJ)

# 清理目标
clean:
	-del -f $(TARGET) *.o 2>nul

# 运行程序
run: $(TARGET)
	$(TARGET)

# 调试版本
debug: CXXFLAGS += -g -DDEBUG
debug: $(TARGET)

# 发布版本
release: CXXFLAGS += -DNDEBUG -s
release: clean $(TARGET)

# 安装（复制到系统目录）
install: $(TARGET)
	copy $(TARGET) C:\Windows\System32\

# 卸载
uninstall:
	-del -f C:\Windows\System32\$(TARGET) 2>nul

# 帮助
help:
	@echo.
	@echo GTBASIC 精灵编辑器 Makefile
	@echo.
	@echo 可用目标:
	@echo   all       - 编译程序（默认）
	@echo   clean     - 清理编译文件
	@echo   run       - 编译并运行程序
	@echo   debug     - 编译调试版本
	@echo   release   - 编译发布版本
	@echo   install   - 安装到系统目录
	@echo   uninstall - 从系统目录卸载
	@echo   help      - 显示此帮助信息
	@echo.

.PHONY: all clean run debug release install uninstall help
