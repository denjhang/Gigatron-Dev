cmake_minimum_required(VERSION 3.16)
project(GigatronTracker CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_C_STANDARD 11)

# ── MinGW64 根目录（可通过 -DMINGW64_ROOT=... 覆盖）─────────
if(NOT DEFINED MINGW64_ROOT)
    set(MINGW64_ROOT "/d/msys64/mingw64")
endif()

# ── 头文件路径 ───────────────────────────────────────────────
set(IMGUI_DIR imgui-master-20251217)

# ── 源文件 ──────────────────────────────────────────────────
set(SOURCES
    main.cpp
    gigatron_emu.c
    winmm.c
    gigatron_gui.c
    music_data.c
    ${IMGUI_DIR}/imgui.cpp
    ${IMGUI_DIR}/imgui_draw.cpp
    ${IMGUI_DIR}/imgui_tables.cpp
    ${IMGUI_DIR}/imgui_widgets.cpp
    ${IMGUI_DIR}/imgui_demo.cpp
    ${IMGUI_DIR}/backends/imgui_impl_sdl2.cpp
    ${IMGUI_DIR}/backends/imgui_impl_opengl3.cpp
    ${IMGUI_DIR}/misc/freetype/imgui_freetype.cpp
)

add_executable(GigatronTracker WIN32 ${SOURCES})

# ── 头文件搜索路径 ───────────────────────────────────────────
target_include_directories(GigatronTracker PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${IMGUI_DIR}
    ${IMGUI_DIR}/backends
    ${IMGUI_DIR}/misc/freetype
    ${MINGW64_ROOT}/include/SDL2
    ${MINGW64_ROOT}/include/freetype2
    ${MINGW64_ROOT}/include
)

# ── 链接参数（使用 pkg-config 验证过的动态库）───────────────
target_link_directories(GigatronTracker PRIVATE ${MINGW64_ROOT}/lib)

target_link_options(GigatronTracker PRIVATE -mwindows)

target_link_libraries(GigatronTracker PRIVATE
    mingw32
    SDL2main
    SDL2
    glew32
    opengl32
    freetype
    winmm
    # SDL2 Windows 系统依赖
    setupapi
    ole32
    oleaut32
    imm32
    version
)
