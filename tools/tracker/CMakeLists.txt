cmake_minimum_required(VERSION 3.16)
project(GigatronTracker CXX C)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_C_STANDARD 11)

# SDL2 与 FreeType 必须和编译器使用同一套运行库。
get_filename_component(MINGW_BIN "${CMAKE_CXX_COMPILER}" DIRECTORY)
get_filename_component(MINGW_PREFIX "${MINGW_BIN}" DIRECTORY)
set(MINGW64_ROOT "${MINGW_PREFIX}" CACHE PATH "MinGW or UCRT64 prefix")
set(IMGUI_DIR ../../third_party/imgui)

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
