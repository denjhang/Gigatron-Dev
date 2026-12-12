#define _WIN32_IE 0x0600 // 确保启用所有通用控件，使用更高的版本
#include <windows.h>
#include <commctrl.h> // 确保在windows.h之后
#include <commdlg.h>
#include <stdio.h>
#include <vector>
#include <string>
#include <cstdint>
#include <algorithm>
#include <cmath> // For floor function

#ifndef min
#define min(a,b) (((a) < (b)) ? (a) : (b))
#endif

#ifndef max
#define max(a,b) (((a) > (b)) ? (a) : (b))
#endif

// 使用Unicode版本
#ifdef MessageBox
#undef MessageBox
#endif
#define MessageBox MessageBoxW
#ifdef CreateWindowEx
#undef CreateWindowEx
#endif
#define CreateWindowEx CreateWindowExW
#ifdef GetOpenFileName
#undef GetOpenFileName
#endif
#define GetOpenFileName GetOpenFileNameW
#ifdef GetSaveFileName
#undef GetSaveFileName
#endif
#define GetSaveFileName GetSaveFileNameW
#ifdef SetWindowText
#undef SetWindowText
#endif
#define SetWindowText SetWindowTextW

// 图标资源ID定义
#define IDI_OPEN        100
#define IDI_SAVE        101
#define IDI_BACK        102
#define IDI_FORWARD     103
#define IDI_UP          104
#define IDI_ZOOM_IN     105
#define IDI_ZOOM_OUT    106
#define IDI_GRID        107
#define IDI_REFRESH     108
#define IDI_ABOUT       109
#define IDI_PENCIL      110
#define IDI_PICKER      111
#define IDI_COLOR       112
#define IDI_LANGUAGE    113
#define IDI_UNDO        114
#define IDI_REDO        115


// TGA文件结构
#pragma pack(push, 1)
struct TgaHeader {
    uint8_t  idLength;
    uint8_t  colourMapType;
    uint8_t  imageType;
    uint16_t colourMapOrigin;
    uint16_t colourMapLength;
    uint8_t  colourMapDepth;
    uint16_t originX;
    uint16_t originY;
    uint16_t width;
    uint16_t height;
    uint8_t  bitsPerPixel;
    uint8_t  imageDescriptor;
};
#pragma pack(pop)

// 绘图工具
enum Tool {
    TOOL_PENCIL,
    TOOL_PICKER
};

enum Language { LANG_EN, LANG_ZH };

struct UIStrings {
    const wchar_t* szAppName;
    const wchar_t* szError;
    const wchar_t* szInfo;
    const wchar_t* szErrorRegisterClass;
    const wchar_t* szErrorCreateWindow;
    const wchar_t* szOpen;
    const wchar_t* szSave;
    const wchar_t* szBack;
    const wchar_t* szForward;
    const wchar_t* szUp;
    const wchar_t* szZoomIn;
    const wchar_t* szZoomOut;
    const wchar_t* szGrid;
    const wchar_t* szRefresh;
    const wchar_t* szAbout;
    const wchar_t* szPencil;
    const wchar_t* szPicker;
    const wchar_t* szColor;
    const wchar_t* szLanguage;
    const wchar_t* szUndo;
    const wchar_t* szRedo;
    const wchar_t* szReady;
    const wchar_t* szTgaFiles;
    const wchar_t* szParentDir;
    const wchar_t* szTgaFilter;
    const wchar_t* szErrorOpenFile;
    const wchar_t* szErrorTgaFormat;
    const wchar_t* szErrorNoImageToSave;
    const wchar_t* szErrorCreateFile;
    const wchar_t* szInfoFileSaved;
    const wchar_t* szAboutText;
    const wchar_t* szStatusFormat;
    const wchar_t* szStatusDirFormat;
    const wchar_t* szCurrentDir;
};

UIStrings g_stringsEN = {
    L"GTBASIC Sprite Editor", L"Error", L"Information",
    L"Window Class Registration Failed!", L"Window Creation Failed!",
    L"Open", L"Save", L"Back", L"Forward", L"Up",
    L"Zoom In", L"Zoom Out", L"Grid", L"Refresh", L"About",
    L"Pencil", L"Picker", L"Color", L"Language", L"Undo", L"Redo",
    L"Ready", L"TGA Files", L".. [Parent Directory]",
    L"TGA Files (*.tga)\0*.tga\0All Files (*.*)\0*.*\0",
    L"Cannot open file: ", L"Unsupported TGA format!",
    L"No image to save!", L"Cannot create file: ", L"File saved successfully!",
    L"GTBASIC Sprite Editor v1.1\n\nUsed to view and edit GTBASIC sprite TGA files\nSupports RGB222 color format",
    L"Size: %dx%d, Depth: %d-bit, Zoom: %dx",
    L"Directory: %s", L"Current Directory"
};

UIStrings g_stringsZH = {
    L"GTBASIC 精灵编辑器", L"错误", L"信息",
    L"窗口类注册失败!", L"窗口创建失败!",
    L"打开", L"保存", L"后退", L"前进", L"上一级",
    L"放大", L"缩小", L"网格", L"刷新", L"关于",
    L"铅笔", L"取色", L"颜色", L"语言", L"撤销", L"重做",
    L"就绪", L"TGA 文件", L".. [上级目录]",
    L"TGA 文件 (*.tga)\0*.tga\0所有文件 (*.*)\0*.*\0",
    L"无法打开文件: ", L"不支持的TGA格式!",
    L"没有可保存的图像!", L"无法创建文件: ", L"文件保存成功!",
    L"GTBASIC 精灵编辑器 v1.1\n\n用于查看和编辑GTBASIC精灵TGA文件\n支持RGB222颜色格式",
    L"尺寸: %dx%d, 深度: %d位, 缩放: %dx",
    L"目录: %s", L"当前目录"
};

UIStrings* S; // Pointer to current strings

// 像素更改记录
struct PixelChange {
    int x, y;
    COLORREF oldColor;
    COLORREF newColor;
};

// 应用程序状态
struct AppState {
    HINSTANCE hInst;
    HWND hWnd;
    HWND hWndToolbar;
    HWND hWndStatus;
    HWND hWndFileList;  // 文件列表控件
    HWND hWndDirEdit;   // 目录地址栏
    HWND hWndColorPanel; // RGB222颜色选择面板
    HBITMAP hBitmap;
    std::vector<uint8_t> tgaData;
    TgaHeader tgaHeader;
    std::wstring currentFile;
    std::wstring currentDir;  // 当前目录
    std::vector<std::wstring> dirHistory;  // 目录历史
    int historyIndex;  // 当前历史索引
    std::vector<std::wstring> fileListStrings; // 用于存储文件列表字符串
    int zoomLevel;
    bool showGrid;
    RECT rcSpriteView; // 精灵绘制区域
    Tool currentTool;
    COLORREF fgColor;
    bool isDrawing;
    Language currentLanguage;
    
    // 撤销/重做相关
    std::vector<PixelChange> undoStack;
    std::vector<PixelChange> redoStack;
    int maxUndoLevels;

    AppState() : hInst(nullptr), hWnd(nullptr), hWndToolbar(nullptr), hWndStatus(nullptr),
                hWndFileList(nullptr), hWndDirEdit(nullptr), hWndColorPanel(nullptr), hBitmap(nullptr),
                tgaData(), tgaHeader(), currentFile(), currentDir(), dirHistory(), historyIndex(-1),
                fileListStrings(), zoomLevel(1), showGrid(false),
                currentTool(TOOL_PENCIL), fgColor(RGB(0,0,0)), isDrawing(false), currentLanguage(LANG_EN),
                maxUndoLevels(100) {
        SetRectEmpty(&rcSpriteView);
    }
};

// 全局变量
AppState g_state;

// 编辑框子类化过程
WNDPROC g_originalEditProc = nullptr;

LRESULT CALLBACK EditSubclassProc(HWND hWnd, UINT message, WPARAM wParam, LPARAM lParam) {
    if (message == WM_KEYDOWN && wParam == VK_RETURN) {
        // 获取编辑框内容
        wchar_t buffer[MAX_PATH];
        GetWindowText(hWnd, buffer, MAX_PATH);
        std::wstring newDir(buffer);
        
        // 检查路径是否存在
        DWORD attrs = GetFileAttributesW(newDir.c_str());
        if (attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY)) {
            if (newDir != g_state.currentDir) {
                // 添加到历史记录
                if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                    g_state.dirHistory.erase(g_state.dirHistory.begin() + g_state.historyIndex + 1, g_state.dirHistory.end());
                }
                g_state.dirHistory.push_back(newDir);
                g_state.historyIndex = (int)g_state.dirHistory.size() - 1;
                SetCurrentDirectory(newDir.c_str());
            }
        } else {
            // 路径无效，显示错误消息
            MessageBox(g_state.hWnd, (std::wstring(S->szErrorOpenFile) + newDir).c_str(), S->szError, MB_ICONERROR | MB_OK);
        }
        return 0; // 阻止默认处理
    }
    return CallWindowProc(g_originalEditProc, hWnd, message, wParam, lParam);
}

// 函数声明
LRESULT CALLBACK WndProc(HWND, UINT, WPARAM, LPARAM);
void InitToolbar(HWND hWnd);
void InitStatusBar(HWND hWnd);
void InitFileList(HWND hWnd);
void InitDirEdit(HWND hWnd);
void RefreshFileList();
void LoadTgaFile(const std::wstring& filename);
void SaveTgaFile(const std::wstring& filename);
void DrawSprite(HDC hdc);
void UpdateWindowTitle();
void ShowAboutDialog();
std::wstring GetCurrentDirectory();
void SetCurrentDirectory(const std::wstring& dir);
void UpdateZoomToFit();
void HandleMouseDraw(HWND hWnd, int x, int y);
void SetPixelData(int x, int y, COLORREF color, bool recordChange = true);
void SetLanguage(Language lang);
void UpdateUIForLanguageChange();
void InitAccelerators();
void InitColorPanel(HWND hWnd);
void RecordPixelChange(int x, int y, COLORREF oldColor, COLORREF newColor);
void Undo();
void Redo();
void UpdateUndoRedoButtons();
COLORREF ConvertRgb6ToRgb24(uint8_t rgb6);

// RGB222转换函数
uint8_t ConvertTo2Bits(uint8_t component) {
    return uint8_t(double(component) / 255.0 * 3.0 + 0.5) * 85;
}

uint8_t ConvertRgb24ToRgb6(uint8_t red, uint8_t green, uint8_t blue) {
    red = ConvertTo2Bits(red);
    green = ConvertTo2Bits(green);
    blue = ConvertTo2Bits(blue);
    return uint8_t(((blue & 0xC0) >> 2) | ((green & 0xC0) >> 4) | ((red & 0xC0) >> 6));
}

// WinMain入口点
int WINAPI wWinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPWSTR lpCmdLine, int nCmdShow) {
    UNREFERENCED_PARAMETER(hPrevInstance);
    UNREFERENCED_PARAMETER(lpCmdLine);
    
    g_state.hInst = hInstance;

    // Set default language
    SetLanguage(g_state.currentLanguage);
    
    // 初始化加速器表
    InitAccelerators();
    
    // 初始化通用控件库
    INITCOMMONCONTROLSEX icex;
    icex.dwSize = sizeof(INITCOMMONCONTROLSEX);
    icex.dwICC = ICC_LISTVIEW_CLASSES | ICC_BAR_CLASSES; // 注册列表视图和工具栏类
    InitCommonControlsEx(&icex);
    
    // 注册窗口类
    WNDCLASSEXW wcex = {
        sizeof(WNDCLASSEXW),
        CS_HREDRAW | CS_VREDRAW,
        WndProc,
        0, // cbClsExtra
        0, // cbWndExtra
        hInstance,
        LoadIcon(nullptr, IDI_APPLICATION),
        LoadCursor(nullptr, IDC_ARROW),
        (HBRUSH)(COLOR_WINDOW + 1),
        nullptr, // lpszMenuName
        L"GTBSpriteEditor",
        LoadIcon(nullptr, IDI_APPLICATION)
    };
    
    if (!RegisterClassExW(&wcex)) {
        MessageBox(nullptr, S->szErrorRegisterClass, S->szError, MB_ICONERROR | MB_OK);
        return 1;
    }
    
    // 创建主窗口
    g_state.hWnd = CreateWindowExW(
        0, L"GTBSpriteEditor", S->szAppName,
        WS_OVERLAPPEDWINDOW,
        CW_USEDEFAULT, CW_USEDEFAULT, 800, 600,
        nullptr, nullptr, hInstance, nullptr);
    
    if (!g_state.hWnd) {
        MessageBox(nullptr, S->szErrorCreateWindow, S->szError, MB_ICONERROR | MB_OK);
        return 1;
    }
    
    // 初始化工具栏和状态栏
    InitToolbar(g_state.hWnd);
    InitStatusBar(g_state.hWnd);
    InitDirEdit(g_state.hWnd);
    // 不再需要初始化颜色面板作为子窗口
    InitFileList(g_state.hWnd);
    
    // 初始化撤销/重做按钮状态
    UpdateUndoRedoButtons();
    
    // 设置当前目录
    g_state.currentDir = GetCurrentDirectory();
    g_state.dirHistory.push_back(g_state.currentDir);
    g_state.historyIndex = 0;
    SetCurrentDirectory(g_state.currentDir);
    
    // 显示窗口
    ShowWindow(g_state.hWnd, nCmdShow);
    UpdateWindow(g_state.hWnd);
    
    // 消息循环
    MSG msg;
    HACCEL hAccelTable = LoadAccelerators(hInstance, MAKEINTRESOURCE(100)); // 加载加速器表
    
    while (GetMessage(&msg, nullptr, 0, 0)) {
        if (!TranslateAccelerator(msg.hwnd, hAccelTable, &msg)) {
            TranslateMessage(&msg);
            DispatchMessage(&msg);
        }
    }
    
    return (int)msg.wParam;
}

// 窗口过程
LRESULT CALLBACK WndProc(HWND hWnd, UINT message, WPARAM wParam, LPARAM lParam) {
    switch (message) {
        case WM_CREATE:
            return 0;
            
        case WM_SIZE:
            {
                // Forward WM_SIZE to toolbar and status bar
                if(g_state.hWndToolbar) SendMessage(g_state.hWndToolbar, WM_SIZE, wParam, lParam);
                if(g_state.hWndStatus) SendMessage(g_state.hWndStatus, WM_SIZE, wParam, lParam);

                // 调整控件大小
                int width = LOWORD(lParam);
                int height = HIWORD(lParam);
                
                // 工具栏和状态栏的高度
                RECT toolbarRect = {0, 0, 0, 0}, statusRect = {0, 0, 0, 0};
                if (g_state.hWndToolbar) {
                    GetClientRect(g_state.hWndToolbar, &toolbarRect);
                }
                if (g_state.hWndStatus) {
                    GetClientRect(g_state.hWndStatus, &statusRect);
                }
                int toolbarHeight = toolbarRect.bottom;
                int statusHeight = statusRect.bottom;
                
                // 文件列表宽度为窗口的1/4
                int fileListWidth = width / 4;
                int dirEditHeight = 25;
                int colorPanelHeight = 60; // RGB222颜色面板高度
               
                // 调整目录地址栏大小
                if (g_state.hWndDirEdit) {
                    SetWindowPos(g_state.hWndDirEdit, nullptr,
                                0, toolbarHeight,
                                fileListWidth, dirEditHeight,
                                SWP_NOZORDER);
                }
               
                // 调整文件列表大小
                if (g_state.hWndFileList) {
                    SetWindowPos(g_state.hWndFileList, nullptr,
                                0, toolbarHeight + dirEditHeight,
                                fileListWidth, height - toolbarHeight - statusHeight - dirEditHeight,
                                SWP_NOZORDER);
                }
                
                // 计算精灵绘制区域（颜色面板直接绘制在主窗口中）
                g_state.rcSpriteView.left = fileListWidth;
                g_state.rcSpriteView.top = toolbarHeight + colorPanelHeight;
                g_state.rcSpriteView.right = width;
                g_state.rcSpriteView.bottom = height - statusHeight;

                UpdateZoomToFit();
                InvalidateRect(hWnd, NULL, TRUE);
            }
            break;
            
        case WM_NOTIFY:
            {
                NMHDR* pnmhdr = (NMHDR*)lParam;
                if (pnmhdr->hwndFrom == g_state.hWndFileList && pnmhdr->code == NM_DBLCLK) {
                    // 双击文件列表项
                    int index = (int)SendMessage(g_state.hWndFileList, LVM_GETNEXTITEM, -1, LVNI_SELECTED);
                    if (index != -1) {
                        wchar_t fileName[MAX_PATH];
                        LVITEMW lvi;
                        memset(&lvi, 0, sizeof(LVITEMW)); // Zero-initialize
                        lvi.mask = LVIF_TEXT;
                        lvi.iItem = index;
                        lvi.iSubItem = 0;
                        lvi.pszText = fileName;
                        lvi.cchTextMax = MAX_PATH;
                        
                        if (SendMessage(g_state.hWndFileList, LVM_GETITEMW, 0, (LPARAM)&lvi)) {
                            std::wstring wFileName(fileName);
                            
                            // 检查是否是上级目录
                            if (wcsncmp(fileName, S->szParentDir, wcslen(S->szParentDir)) == 0) {
                                // 转到上级目录
                                size_t pos = g_state.currentDir.find_last_of(L"\\/");
                                if (pos != std::wstring::npos) {
                                    std::wstring parentDir = g_state.currentDir.substr(0, pos);
                                    if (!parentDir.empty()) {
                                        // 添加到历史记录
                                        if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                                            g_state.dirHistory.erase(g_state.dirHistory.begin() + g_state.historyIndex + 1, g_state.dirHistory.end());
                                        }
                                        g_state.dirHistory.push_back(parentDir);
                                        g_state.historyIndex = (int)g_state.dirHistory.size() - 1;
                                        SetCurrentDirectory(parentDir);
                                    }
                                }
                            }
                            // 检查是否是目录
                            else if (fileName[0] == L'[' && fileName[wcslen(fileName)-1] == L']') {
                                // 提取目录名
                                wchar_t dirName[MAX_PATH];
                                wcsncpy(dirName, fileName + 1, wcslen(fileName) - 2);
                                dirName[wcslen(fileName)-2] = L'\0'; // Null-terminate
                                
                                std::wstring fullDirName = g_state.currentDir + L"\\" + std::wstring(dirName);
                                
                                // 添加到历史记录
                                if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                                    g_state.dirHistory.erase(g_state.dirHistory.begin() + g_state.historyIndex + 1, g_state.dirHistory.end());
                                }
                                g_state.dirHistory.push_back(fullDirName);
                                g_state.historyIndex = (int)g_state.dirHistory.size() - 1;
                                SetCurrentDirectory(fullDirName);
                            }
                            // 否则是TGA文件
                            else {
                                std::wstring fullFileName = g_state.currentDir + L"\\" + wFileName;
                                LoadTgaFile(fullFileName);
                            }
                        }
                    }
                }
            }
            break;
            
        case WM_COMMAND:
            {
                int wmId = LOWORD(wParam);
                switch (wmId) {
                    case 2001: // 目录地址栏
                        if (HIWORD(wParam) == EN_CHANGE) {
                            // 地址栏内容改变，暂时不处理
                        } else if (HIWORD(wParam) == EN_KILLFOCUS) {
                            // 失去焦点时检查路径
                            wchar_t buffer[MAX_PATH];
                            GetWindowText(g_state.hWndDirEdit, buffer, MAX_PATH);
                            std::wstring newDir(buffer);
                            
                            // 检查路径是否存在
                            DWORD attrs = GetFileAttributesW(newDir.c_str());
                            if (attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY)) {
                                if (newDir != g_state.currentDir) {
                                    // 添加到历史记录
                                    if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                                        g_state.dirHistory.erase(g_state.dirHistory.begin() + g_state.historyIndex + 1, g_state.dirHistory.end());
                                    }
                                    g_state.dirHistory.push_back(newDir);
                                    g_state.historyIndex = (int)g_state.dirHistory.size() - 1;
                                    SetCurrentDirectory(newDir);
                                }
                            }
                        }
                        break;
                    case 1001: // 打开文件
                        {
                            OPENFILENAMEW ofn;
                            memset(&ofn, 0, sizeof(OPENFILENAMEW)); // Zero-initialize
                            ofn.lStructSize = sizeof(OPENFILENAMEW);
                            ofn.hwndOwner = hWnd;
                            ofn.lpstrFilter = S->szTgaFilter;
                            wchar_t szFile[MAX_PATH] = {0}; // Use MAX_PATH for consistency
                            ofn.lpstrFile = szFile;
                            ofn.nMaxFile = MAX_PATH;
                            ofn.Flags = OFN_FILEMUSTEXIST | OFN_HIDEREADONLY;
                            
                            if (GetOpenFileName(&ofn)) {
                                std::wstring filename(szFile);
                                LoadTgaFile(filename);
                            }
                        }
                        break;
                        
                    case 1002: // 保存文件
                        {
                            OPENFILENAMEW ofn;
                            memset(&ofn, 0, sizeof(OPENFILENAMEW)); // Zero-initialize
                            ofn.lStructSize = sizeof(OPENFILENAMEW);
                            ofn.hwndOwner = hWnd;
                            ofn.lpstrFilter = S->szTgaFilter;
                            wchar_t szFile[MAX_PATH] = {0}; // Use MAX_PATH for consistency
                            ofn.lpstrFile = szFile;
                            ofn.nMaxFile = MAX_PATH;
                            ofn.Flags = OFN_OVERWRITEPROMPT | OFN_HIDEREADONLY;
                            
                            if (GetSaveFileName(&ofn)) {
                                std::wstring filename(szFile);
                                SaveTgaFile(filename);
                            }
                        }
                        break;
                        
                    case 1003: // 后退
                        if (g_state.historyIndex > 0) {
                            g_state.historyIndex--;
                            SetCurrentDirectory(g_state.dirHistory[g_state.historyIndex]);
                        }
                        break;
                        
                    case 1004: // 前进
                        if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                            g_state.historyIndex++;
                            SetCurrentDirectory(g_state.dirHistory[g_state.historyIndex]);
                        }
                        break;
                        
                    case 1005: // 上一级
                        {
                            size_t pos = g_state.currentDir.find_last_of(L"\\/");
                            if (pos != std::wstring::npos) {
                                std::wstring parentDir = g_state.currentDir.substr(0, pos);
                                if (!parentDir.empty()) {
                                    // 添加到历史记录
                                    if (g_state.historyIndex < (int)g_state.dirHistory.size() - 1) {
                                        g_state.dirHistory.erase(g_state.dirHistory.begin() + g_state.historyIndex + 1, g_state.dirHistory.end());
                                    }
                                    g_state.dirHistory.push_back(parentDir);
                                    g_state.historyIndex = (int)g_state.dirHistory.size() - 1;
                                    SetCurrentDirectory(parentDir);
                                }
                            }
                        }
                        break;
                        
                    case 1006: // 放大
                        g_state.zoomLevel = min(g_state.zoomLevel + 1, 10);
                        InvalidateRect(hWnd, nullptr, TRUE);
                        break;
                        
                    case 1007: // 缩小
                        g_state.zoomLevel = max(g_state.zoomLevel - 1, 1);
                        InvalidateRect(hWnd, nullptr, TRUE);
                        break;
                        
                    case 1008: // 显示网格
                        g_state.showGrid = !g_state.showGrid;
                        InvalidateRect(hWnd, nullptr, TRUE);
                        break;
                        
                    case 1009: // 刷新文件列表
                        RefreshFileList();
                        break;
                        
                    case 1010: // 关于
                        ShowAboutDialog();
                        break;
                    
                    case 1011: // 铅笔
                        g_state.currentTool = TOOL_PENCIL;
                        break;

                    case 1012: // 取色器
                        g_state.currentTool = TOOL_PICKER;
                        break;

                    // 移除颜色选择器功能，使用固定的RGB222颜色面板
                    // case 1013: // 选择颜色
                    //     {
                    //         CHOOSECOLOR cc;
                    //         static COLORREF acrCustClr[16];
                    //         ZeroMemory(&cc, sizeof(cc));
                    //         cc.lStructSize = sizeof(cc);
                    //         cc.hwndOwner = hWnd;
                    //         cc.lpCustColors = (LPDWORD) acrCustClr;
                    //         cc.rgbResult = g_state.fgColor;
                    //         cc.Flags = CC_FULLOPEN | CC_RGBINIT;
                    //         if (ChooseColor(&cc)==TRUE) {
                    //             g_state.fgColor = cc.rgbResult;
                    //         }
                    //     }
                    //     break;

                    case 1014: // 切换语言
                        g_state.currentLanguage = (g_state.currentLanguage == LANG_EN) ? LANG_ZH : LANG_EN;
                        SetLanguage(g_state.currentLanguage);
                        UpdateUIForLanguageChange();
                        break;

                    case 1015: // 撤销
                        Undo();
                        break;

                    case 1016: // 重做
                        Redo();
                        break;

                    default:
                        return DefWindowProc(hWnd, message, wParam, lParam);
                }
            }
            break;
            
        case WM_LBUTTONDOWN:
            {
                int xPos = LOWORD(lParam);
                int yPos = HIWORD(lParam);
                POINT pt = {xPos, yPos};
                
                // 检查是否点击了颜色面板
                RECT colorPanelRect;
                colorPanelRect.left = g_state.rcSpriteView.left;
                colorPanelRect.right = g_state.rcSpriteView.right;
                colorPanelRect.top = g_state.rcSpriteView.top - 60; // 60像素高度的颜色面板
                colorPanelRect.bottom = g_state.rcSpriteView.top;
                
                if (PtInRect(&colorPanelRect, pt)) {
                    // 计算点击的颜色（8x8网格）
                    int cellWidth = (colorPanelRect.right - colorPanelRect.left - 10) / 8; // 留出边距
                    int cellHeight = (colorPanelRect.bottom - colorPanelRect.top - 10) / 8;
                    int startX = colorPanelRect.left + 5; // 左边距
                    int startY = colorPanelRect.top + 5;  // 上边距
                    
                    int col = (xPos - startX) / cellWidth;
                    int row = (yPos - startY) / cellHeight;
                    
                    if (col >= 0 && col < 8 && row >= 0 && row < 8) {
                        // 计算RGB222值（8x8=64色）
                        uint8_t rgb6 = (row << 3) | col;
                        g_state.fgColor = ConvertRgb6ToRgb24(rgb6);
                        
                        // 更新状态栏显示当前颜色
                        wchar_t colorInfo[256];
                        swprintf(colorInfo, 256, L"RGB: (%d, %d, %d) RGB222: %02X",
                                 GetRValue(g_state.fgColor), GetGValue(g_state.fgColor), GetBValue(g_state.fgColor), rgb6);
                        SendMessage(g_state.hWndStatus, SB_SETTEXT, 1, (LPARAM)colorInfo);
                        
                        // 重绘整个窗口以更新颜色选择
                        InvalidateRect(hWnd, NULL, TRUE);
                        return 0;
                    }
                }
                
                if (PtInRect(&g_state.rcSpriteView, pt)) {
                    g_state.isDrawing = true;
                    SetCapture(hWnd);
                    HandleMouseDraw(hWnd, xPos, yPos);
                }
            }
            break;

        case WM_MOUSEMOVE:
            if (g_state.isDrawing) {
                int xPos = LOWORD(lParam);
                int yPos = HIWORD(lParam);
                HandleMouseDraw(hWnd, xPos, yPos);
            }
            break;

        case WM_LBUTTONUP:
            if (g_state.isDrawing) {
                g_state.isDrawing = false;
                ReleaseCapture();
            }
            break;

        case WM_PAINT:
            {
                PAINTSTRUCT ps;
                HDC hdc = BeginPaint(hWnd, &ps);
               
                // 绘制背景
                RECT rect;
                GetClientRect(hWnd, &rect);
                FillRect(hdc, &rect, (HBRUSH)(COLOR_WINDOW + 1));
               
                // 直接绘制RGB222颜色选择面板（不使用子窗口）
                RECT colorPanelRect;
                colorPanelRect.left = g_state.rcSpriteView.left;
                colorPanelRect.right = g_state.rcSpriteView.right;
                colorPanelRect.top = g_state.rcSpriteView.top - 60; // 60像素高度的颜色面板
                colorPanelRect.bottom = g_state.rcSpriteView.top;
                
                // 绘制面板背景
                FillRect(hdc, &colorPanelRect, (HBRUSH)GetStockObject(WHITE_BRUSH));
                
                // 绘制边框
                HPEN hBorderPen = CreatePen(PS_SOLID, 1, RGB(0, 0, 0));
                HPEN oldPen = (HPEN)SelectObject(hdc, hBorderPen);
                SelectObject(hdc, GetStockObject(NULL_BRUSH));
                Rectangle(hdc, colorPanelRect.left, colorPanelRect.top, colorPanelRect.right, colorPanelRect.bottom);
                SelectObject(hdc, oldPen);
                DeleteObject(hBorderPen);
                
                // 绘制RGB222颜色网格（8x8=64色）
                int cellWidth = (colorPanelRect.right - colorPanelRect.left - 10) / 8; // 留出边距
                int cellHeight = (colorPanelRect.bottom - colorPanelRect.top - 10) / 8;
                int startX = colorPanelRect.left + 5; // 左边距
                int startY = colorPanelRect.top + 5;  // 上边距
                
                for (int row = 0; row < 8; row++) {
                    for (int col = 0; col < 8; col++) {
                        // 计算RGB222值（8x8=64色）
                        uint8_t rgb6 = (row << 3) | col;
                        COLORREF color = ConvertRgb6ToRgb24(rgb6);
                        
                        // 计算单元格位置
                        RECT cellRect;
                        cellRect.left = startX + col * cellWidth;
                        cellRect.top = startY + row * cellHeight;
                        cellRect.right = cellRect.left + cellWidth - 1; // 留出间隔
                        cellRect.bottom = cellRect.top + cellHeight - 1; // 留出间隔
                        
                        // 绘制颜色块
                        HBRUSH hBrush = CreateSolidBrush(color);
                        FillRect(hdc, &cellRect, hBrush);
                        DeleteObject(hBrush);
                        
                        // 如果是当前选中的颜色，绘制边框
                        if (color == g_state.fgColor) {
                            HPEN hPen = CreatePen(PS_SOLID, 2, RGB(0, 0, 0));
                            HPEN oldPen = (HPEN)SelectObject(hdc, hPen);
                            SelectObject(hdc, GetStockObject(NULL_BRUSH));
                            Rectangle(hdc, cellRect.left, cellRect.top, cellRect.right, cellRect.bottom);
                            SelectObject(hdc, oldPen);
                            DeleteObject(hPen);
                        }
                    }
                }
                
                // 在状态栏显示当前颜色
                wchar_t colorInfo[256];
                swprintf(colorInfo, 256, L"RGB: (%d, %d, %d) RGB222: %02X",
                         GetRValue(g_state.fgColor), GetGValue(g_state.fgColor), GetBValue(g_state.fgColor),
                         (uint8_t)(((GetRValue(g_state.fgColor) & 0xC0) >> 6) | ((GetGValue(g_state.fgColor) & 0xC0) >> 4) | ((GetBValue(g_state.fgColor) & 0xC0) >> 2)));
                SendMessage(g_state.hWndStatus, SB_SETTEXT, 1, (LPARAM)colorInfo);
               
                // 绘制精灵
                if (g_state.hBitmap) {
                    DrawSprite(hdc);
                }
               
                EndPaint(hWnd, &ps);
            }
            break;
            
        case WM_DESTROY:
            if (g_state.hBitmap) {
                DeleteObject(g_state.hBitmap);
                g_state.hBitmap = nullptr;
            }
            PostQuitMessage(0);
            break;
            
        default:
            return DefWindowProc(hWnd, message, wParam, lParam);
    }
    return 0;
}

// 初始化工具栏
void InitToolbar(HWND hWnd) {
    g_state.hWndToolbar = CreateWindowExW(
        0, TOOLBARCLASSNAMEW, nullptr,
        WS_CHILD | WS_VISIBLE | TBSTYLE_FLAT | TBSTYLE_TOOLTIPS,
        0, 0, 0, 0, hWnd, nullptr, g_state.hInst, nullptr);
    
    // 设置工具栏按钮
    SendMessage(g_state.hWndToolbar, TB_BUTTONSTRUCTSIZE, sizeof(TBBUTTON), 0);
    
    // 添加按钮
    TBBUTTON tbb[] = {
        {0, 1001, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szOpen},
        {1, 1002, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szSave},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {2, 1003, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szBack},
        {3, 1004, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szForward},
        {4, 1005, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szUp},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {14, 1015, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szUndo},
        {15, 1016, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szRedo},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {5, 1006, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szZoomIn},
        {6, 1007, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szZoomOut},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {7, 1008, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szGrid},
        {8, 1009, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szRefresh},
        {9, 1010, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szAbout},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {10, 1011, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szPencil},
        {11, 1012, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szPicker},
        // 移除颜色按钮，使用固定的RGB222颜色面板
        // {12, 1013, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szColor},
        {0, 0, TBSTATE_ENABLED, BTNS_SEP, {0}, 0, 0},
        {13, 1014, TBSTATE_ENABLED, BTNS_BUTTON, {0}, 0, (INT_PTR)S->szLanguage}
    };
    
    // 创建图像列表
    HIMAGELIST hImageList = ImageList_Create(16, 16, ILC_COLOR32 | ILC_MASK, 16, 0);
    
    // 从资源文件加载自定义图标
    HICON hIcon;
    
    // 0: 打开
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_OPEN));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 1: 保存
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_SAVE));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 2: 后退
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_BACK));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 3: 前进
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_FORWARD));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 4: 上一级
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_UP));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 5: 放大
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_ZOOM_IN));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 6: 缩小
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_ZOOM_OUT));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 7: 网格
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_GRID));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 8: 刷新
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_REFRESH));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 9: 关于
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_ABOUT));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 10: 铅笔
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_PENCIL));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 11: 取色
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_PICKER));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 12: 颜色
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_COLOR));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 13: 语言
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_LANGUAGE));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 14: 撤销
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_UNDO));
    ImageList_AddIcon(hImageList, hIcon);
    
    // 15: 重做
    hIcon = LoadIcon(g_state.hInst, MAKEINTRESOURCE(IDI_REDO));
    ImageList_AddIcon(hImageList, hIcon);
    
    SendMessage(g_state.hWndToolbar, TB_SETIMAGELIST, 0, (LPARAM)hImageList);
    SendMessage(g_state.hWndToolbar, TB_ADDBUTTONS, sizeof(tbb)/sizeof(TBBUTTON), (LPARAM)&tbb);
    
    // 自动调整工具栏大小
    SendMessage(g_state.hWndToolbar, TB_AUTOSIZE, 0, 0);
}

// 初始化状态栏
void InitStatusBar(HWND hWnd) {
    g_state.hWndStatus = CreateWindowExW(
        0, STATUSCLASSNAMEW, nullptr,
        WS_CHILD | WS_VISIBLE | SBARS_SIZEGRIP,
        0, 0, 0, 0, hWnd, nullptr, g_state.hInst, nullptr);
    
    // 设置状态栏部分
    int statwidths[] = {200, -1};
    SendMessage(g_state.hWndStatus, SB_SETPARTS, 2, (LPARAM)statwidths);
    SendMessage(g_state.hWndStatus, SB_SETTEXT, 0, (LPARAM)S->szReady);
}

// 初始化目录地址栏
void InitDirEdit(HWND hWnd) {
    g_state.hWndDirEdit = CreateWindowExW(
        WS_EX_CLIENTEDGE, L"EDIT", nullptr,
        WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL,
        0, 0, 200, 25,
        hWnd, (HMENU)2001, g_state.hInst, nullptr);
    
    // 设置字体
    HFONT hFont = (HFONT)GetStockObject(DEFAULT_GUI_FONT);
    SendMessage(g_state.hWndDirEdit, WM_SETFONT, (WPARAM)hFont, TRUE);
    
    // 子类化编辑框以捕获回车键
    g_originalEditProc = (WNDPROC)SetWindowLongPtr(g_state.hWndDirEdit, GWLP_WNDPROC, (LONG_PTR)EditSubclassProc);
}

// 初始化文件列表
void InitFileList(HWND hWnd) {
    g_state.hWndFileList = CreateWindowExW(
        WS_EX_CLIENTEDGE, WC_LISTVIEWW, nullptr,
        WS_CHILD | WS_VISIBLE | LVS_REPORT | LVS_SINGLESEL,
        0, 0, 200, 300,
        hWnd, nullptr, g_state.hInst, nullptr);
    
    // 设置列
    LVCOLUMNW lvc;
    memset(&lvc, 0, sizeof(LVCOLUMNW)); // Zero-initialize
    lvc.mask = LVCF_FMT | LVCF_WIDTH | LVCF_TEXT | LVCF_SUBITEM;
    lvc.fmt = LVCFMT_LEFT;
    lvc.cx = 180;
    lvc.pszText = (LPWSTR)S->szTgaFiles;
    lvc.iSubItem = 0;
    SendMessage(g_state.hWndFileList, LVM_INSERTCOLUMNW, 0, (LPARAM)&lvc);
    
    // 添加双击事件处理
    SetWindowLongPtr(g_state.hWndFileList, GWLP_USERDATA, (LONG_PTR)hWnd);
}

// 获取当前目录
std::wstring GetCurrentDirectory() {
    wchar_t buffer[MAX_PATH];
    GetCurrentDirectoryW(MAX_PATH, buffer);
    return std::wstring(buffer);
}

// 设置当前目录
void SetCurrentDirectory(const std::wstring& dir) {
    g_state.currentDir = dir;
    
    // 更新目录地址栏
    if (g_state.hWndDirEdit) {
        SetWindowText(g_state.hWndDirEdit, dir.c_str());
    }
    
    // 刷新文件列表
    RefreshFileList();
}

// 刷新文件列表
void RefreshFileList() {
    if (!g_state.hWndFileList) return;
    
    // 清空列表和字符串存储
    SendMessage(g_state.hWndFileList, LVM_DELETEALLITEMS, 0, 0);
    g_state.fileListStrings.clear();
    
    // 添加上级目录
    if (!g_state.currentDir.empty()) {
        LVITEMW lvi;
        memset(&lvi, 0, sizeof(LVITEMW)); // Zero-initialize
        lvi.mask = LVIF_TEXT;
        lvi.iItem = 0;
        lvi.iSubItem = 0;
        g_state.fileListStrings.push_back(S->szParentDir);
        lvi.pszText = (LPWSTR)g_state.fileListStrings.back().c_str();
        SendMessage(g_state.hWndFileList, LVM_INSERTITEMW, 0, (LPARAM)&lvi);
    }
    
    // 构建搜索路径
    std::wstring searchPath;
    if (!g_state.currentDir.empty()) {
        searchPath = g_state.currentDir + L"\\*";
    } else {
        searchPath = L"*";
    }
    
    // 查找文件和目录
    WIN32_FIND_DATAW findData;
    HANDLE hFind = FindFirstFileW(searchPath.c_str(), &findData);
    
    if (hFind != INVALID_HANDLE_VALUE) {
        do {
            // 跳过当前目录和上级目录
            if (wcscmp(findData.cFileName, L".") == 0 || wcscmp(findData.cFileName, L"..") == 0) {
                continue;
            }
            
            // 添加目录
            if (findData.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
                LVITEMW lvi;
                memset(&lvi, 0, sizeof(LVITEMW)); // Zero-initialize
                lvi.mask = LVIF_TEXT;
                lvi.iItem = 0;
                lvi.iSubItem = 0;
                
                // 创建显示名称
                std::wstring displayName = L"[" + std::wstring(findData.cFileName) + L"]";
                g_state.fileListStrings.push_back(displayName); // 存储字符串
                lvi.pszText = (LPWSTR)g_state.fileListStrings.back().c_str();
                
                SendMessage(g_state.hWndFileList, LVM_INSERTITEMW, 0, (LPARAM)&lvi);
            }
        } while (FindNextFileW(hFind, &findData));
        
        FindClose(hFind);
        
        // 再次查找TGA文件
        hFind = FindFirstFileW(searchPath.c_str(), &findData);
        
        if (hFind != INVALID_HANDLE_VALUE) {
            do {
                // 跳过当前目录和上级目录
                if (wcscmp(findData.cFileName, L".") == 0 || wcscmp(findData.cFileName, L"..") == 0) {
                    continue;
                }
                
                // 只添加TGA文件
                if (!(findData.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) {
                    int len = wcslen(findData.cFileName);
                    if (len > 4 && _wcsicmp(findData.cFileName + len - 4, L".tga") == 0) {
                        LVITEMW lvi;
                        memset(&lvi, 0, sizeof(LVITEMW)); // Zero-initialize
                        lvi.mask = LVIF_TEXT;
                        lvi.iItem = 0;
                        lvi.iSubItem = 0;
                        g_state.fileListStrings.push_back(findData.cFileName); // 存储字符串
                        lvi.pszText = (LPWSTR)g_state.fileListStrings.back().c_str();
                        
                        SendMessage(g_state.hWndFileList, LVM_INSERTITEMW, 0, (LPARAM)&lvi);
                    }
                }
            } while (FindNextFileW(hFind, &findData));
            
            FindClose(hFind);
        }
    }
    
    // 更新状态栏
    wchar_t status[256];
    swprintf(status, 256, S->szStatusDirFormat,
             g_state.currentDir.empty() ? S->szCurrentDir : g_state.currentDir.c_str());
    SendMessage(g_state.hWndStatus, SB_SETTEXT, 0, (LPARAM)status);
}

// 加载TGA文件
void LoadTgaFile(const std::wstring& filename) {
    FILE* file = _wfopen(filename.c_str(), L"rb"); // Use _wfopen for wide character paths
    if (!file) {
        MessageBox(g_state.hWnd, (std::wstring(S->szErrorOpenFile) + filename).c_str(), S->szError, MB_ICONERROR | MB_OK);
        return;
    }
    
    // 读取TGA头
    fread(&g_state.tgaHeader, sizeof(TgaHeader), 1, file);
    
    // 验证TGA格式
    if (g_state.tgaHeader.colourMapType != 0 || 
        (g_state.tgaHeader.imageType != 2 && g_state.tgaHeader.imageType != 10) ||
        (g_state.tgaHeader.bitsPerPixel != 24 && g_state.tgaHeader.bitsPerPixel != 32)) {
        fclose(file);
        MessageBox(g_state.hWnd, S->szErrorTgaFormat, S->szError, MB_ICONERROR | MB_OK);
        return;
    }
    
    // 跳过图像ID和颜色映射
    if (g_state.tgaHeader.idLength > 0) {
        fseek(file, g_state.tgaHeader.idLength, SEEK_CUR);
    }
    
    // 读取图像数据
    int dataSize = g_state.tgaHeader.width * g_state.tgaHeader.height * (g_state.tgaHeader.bitsPerPixel / 8);
    g_state.tgaData.resize(dataSize);
    fread(g_state.tgaData.data(), 1, dataSize, file);
    
    fclose(file);
    
    // 创建位图
    if (g_state.hBitmap) {
        DeleteObject(g_state.hBitmap);
    }
    
    HDC hdc = GetDC(g_state.hWnd);
    g_state.hBitmap = CreateCompatibleBitmap(hdc, g_state.tgaHeader.width, g_state.tgaHeader.height);
    
    // 转换TGA数据到位图
    HDC memDC = CreateCompatibleDC(hdc);
    HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
    
    // 将TGA数据转换为RGB222格式并绘制到位图
    for (int y = 0; y < g_state.tgaHeader.height; y++) {
        for (int x = 0; x < g_state.tgaHeader.width; x++) {
            int index = y * g_state.tgaHeader.width + x;
            int dataIndex = index * (g_state.tgaHeader.bitsPerPixel / 8);
            
            uint8_t blue = g_state.tgaData[dataIndex];
            uint8_t green = g_state.tgaData[dataIndex + 1];
            uint8_t red = g_state.tgaData[dataIndex + 2];
            
            // 转换为RGB222格式
            uint8_t rgb6 = ConvertRgb24ToRgb6(red, green, blue);
            
            // 扩展为8位颜色
            uint8_t r = ((rgb6 & 0x03) << 6) | ((rgb6 & 0x03) << 4) | ((rgb6 & 0x03) << 2) | (rgb6 & 0x03);
            uint8_t g = (((rgb6 & 0x0C) >> 2) << 6) | (((rgb6 & 0x0C) >> 2) << 4) | (((rgb6 & 0x0C) >> 2) << 2) | ((rgb6 & 0x0C) >> 2);
            uint8_t b = (((rgb6 & 0x30) >> 4) << 6) | (((rgb6 & 0x30) >> 4) << 4) | (((rgb6 & 0x30) >> 4) << 2) | ((rgb6 & 0x30) >> 4);
            
            // Adjust y-coordinate for vertical flip based on TGA imageDescriptor bit 5
            int targetY = y;
            if (! (g_state.tgaHeader.imageDescriptor & 0x20) ) { // If bit 5 is 0, image is bottom-to-top
                targetY = g_state.tgaHeader.height - 1 - y;
            }

            // Adjust x-coordinate for horizontal flip based on TGA imageDescriptor bit 4
            int targetX = x;
            if (g_state.tgaHeader.imageDescriptor & 0x10) { // If bit 4 is 1, image is right-to-left
                targetX = g_state.tgaHeader.width - 1 - x;
            }

            SetPixel(memDC, targetX, targetY, RGB(r, g, b));
        }
    }
    
    SelectObject(memDC, oldBitmap);
    DeleteDC(memDC);
    
    ReleaseDC(g_state.hWnd, hdc);
    
    g_state.currentFile = filename;
    UpdateWindowTitle();

    UpdateZoomToFit();
    
    // 更新状态栏
    wchar_t status[256];
    swprintf(status, 256, S->szStatusFormat,
             g_state.tgaHeader.width, g_state.tgaHeader.height, g_state.tgaHeader.bitsPerPixel, g_state.zoomLevel);
    SendMessage(g_state.hWndStatus, SB_SETTEXT, 0, (LPARAM)status);
    
    // 重绘窗口
    InvalidateRect(g_state.hWnd, nullptr, TRUE);
}

// 保存TGA文件
void SaveTgaFile(const std::wstring& filename) {
    if (!g_state.hBitmap) {
        MessageBox(g_state.hWnd, S->szErrorNoImageToSave, S->szError, MB_ICONERROR | MB_OK);
        return;
    }
    
    FILE* file = _wfopen(filename.c_str(), L"wb"); // Use _wfopen for wide character paths
    if (!file) {
        MessageBox(g_state.hWnd, (std::wstring(S->szErrorCreateFile) + filename).c_str(), S->szError, MB_ICONERROR | MB_OK);
        return;
    }
    
    // 写入TGA头
    fwrite(&g_state.tgaHeader, sizeof(TgaHeader), 1, file);
    
    // 写入图像数据
    fwrite(g_state.tgaData.data(), 1, g_state.tgaData.size(), file);
    
    fclose(file);
    
    g_state.currentFile = filename;
    UpdateWindowTitle();
    
    MessageBox(g_state.hWnd, S->szInfoFileSaved, S->szInfo, MB_ICONINFORMATION | MB_OK);
}

// 绘制精灵
void DrawSprite(HDC hdc) {
    if (!g_state.hBitmap || IsRectEmpty(&g_state.rcSpriteView)) return;

    // 用灰色填充背景
    FillRect(hdc, &g_state.rcSpriteView, (HBRUSH)GetStockObject(LTGRAY_BRUSH));

    HDC memDC = CreateCompatibleDC(hdc);
    HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
    
    int scaledWidth = g_state.tgaHeader.width * g_state.zoomLevel;
    int scaledHeight = g_state.tgaHeader.height * g_state.zoomLevel;

    // 计算居中位置
    int viewWidth = g_state.rcSpriteView.right - g_state.rcSpriteView.left;
    int viewHeight = g_state.rcSpriteView.bottom - g_state.rcSpriteView.top;

    int spriteX = g_state.rcSpriteView.left + (viewWidth - scaledWidth) / 2;
    int spriteY = g_state.rcSpriteView.top + (viewHeight - scaledHeight) / 2;
    
    // 缩放绘制
    StretchBlt(hdc, spriteX, spriteY, scaledWidth, scaledHeight,
               memDC, 0, 0, g_state.tgaHeader.width, g_state.tgaHeader.height, SRCCOPY);
    
    // 绘制网格
    if (g_state.showGrid && g_state.zoomLevel > 2) {
        HPEN hPen = CreatePen(PS_SOLID, 1, RGB(128, 128, 128));
        HPEN oldPen = (HPEN)SelectObject(hdc, hPen);
        
        for (int x = 0; x <= g_state.tgaHeader.width; x++) {
            MoveToEx(hdc, spriteX + x * g_state.zoomLevel, spriteY, nullptr);
            LineTo(hdc, spriteX + x * g_state.zoomLevel, spriteY + scaledHeight);
        }
        
        for (int y = 0; y <= g_state.tgaHeader.height; y++) {
            MoveToEx(hdc, spriteX, spriteY + y * g_state.zoomLevel, nullptr);
            LineTo(hdc, spriteX + scaledWidth, spriteY + y * g_state.zoomLevel);
        }
        
        SelectObject(hdc, oldPen);
        DeleteObject(hPen);
    }
    
    SelectObject(memDC, oldBitmap);
    DeleteDC(memDC);
}

// 更新窗口标题
void UpdateWindowTitle() {
    std::wstring title = S->szAppName;
    if (!g_state.currentFile.empty()) {
        title += L" - " + g_state.currentFile;
    }
    SetWindowText(g_state.hWnd, title.c_str());
}

// 显示关于对话框
void ShowAboutDialog() {
    MessageBox(g_state.hWnd, S->szAboutText, S->szAbout, MB_ICONINFORMATION | MB_OK);
}

void UpdateZoomToFit() {
    if (g_state.tgaHeader.width == 0 || g_state.tgaHeader.height == 0 || IsRectEmpty(&g_state.rcSpriteView)) {
        g_state.zoomLevel = 1;
        return;
    }

    int viewWidth = g_state.rcSpriteView.right - g_state.rcSpriteView.left - 20; // 留出边距
    int viewHeight = g_state.rcSpriteView.bottom - g_state.rcSpriteView.top - 20;

    if (viewWidth <= 0 || viewHeight <= 0) {
        g_state.zoomLevel = 1;
        return;
    }

    double scaleX = (double)viewWidth / g_state.tgaHeader.width;
    double scaleY = (double)viewHeight / g_state.tgaHeader.height;
    
    g_state.zoomLevel = max(1, (int)floor(min(scaleX, scaleY)));

    // 更新状态栏
    wchar_t status[256];
    swprintf(status, 256, S->szStatusFormat,
             g_state.tgaHeader.width, g_state.tgaHeader.height, g_state.tgaHeader.bitsPerPixel, g_state.zoomLevel);
    SendMessage(g_state.hWndStatus, SB_SETTEXT, 0, (LPARAM)status);
}

void HandleMouseDraw(HWND hWnd, int mouseX, int mouseY) {
    if (!g_state.hBitmap) return;

    // 计算图像在视图中的实际位置和大小
    int viewWidth = g_state.rcSpriteView.right - g_state.rcSpriteView.left;
    int viewHeight = g_state.rcSpriteView.bottom - g_state.rcSpriteView.top;
    int scaledWidth = g_state.tgaHeader.width * g_state.zoomLevel;
    int scaledHeight = g_state.tgaHeader.height * g_state.zoomLevel;
    int spriteX = g_state.rcSpriteView.left + (viewWidth - scaledWidth) / 2;
    int spriteY = g_state.rcSpriteView.top + (viewHeight - scaledHeight) / 2;

    // 将鼠标坐标转换为图像像素坐标
    int pixelX = (mouseX - spriteX) / g_state.zoomLevel;
    int pixelY = (mouseY - spriteY) / g_state.zoomLevel;

    // 检查坐标是否在图像范围内
    if (pixelX >= 0 && pixelX < g_state.tgaHeader.width && pixelY >= 0 && pixelY < g_state.tgaHeader.height) {
        if (g_state.currentTool == TOOL_PENCIL) {
            // 获取旧颜色并记录更改
            HDC hdc = GetDC(hWnd);
            HDC memDC = CreateCompatibleDC(hdc);
            HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
            // 获取旧颜色（SetPixelData会自动记录更改）
            SelectObject(memDC, oldBitmap);
            DeleteDC(memDC);
            ReleaseDC(hWnd, hdc);
            
            // 设置新颜色（SetPixelData会自动记录更改）
            SetPixelData(pixelX, pixelY, g_state.fgColor, true);
           
            // 重绘被修改的区域
            RECT invalidRect;
            invalidRect.left = spriteX + pixelX * g_state.zoomLevel;
            invalidRect.top = spriteY + pixelY * g_state.zoomLevel;
            invalidRect.right = invalidRect.left + g_state.zoomLevel;
            invalidRect.bottom = invalidRect.top + g_state.zoomLevel;
            InvalidateRect(hWnd, &invalidRect, FALSE);

        } else if (g_state.currentTool == TOOL_PICKER) {
            HDC hdc = GetDC(hWnd);
            HDC memDC = CreateCompatibleDC(hdc);
            HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
            g_state.fgColor = GetPixel(memDC, pixelX, pixelY);
            SelectObject(memDC, oldBitmap);
            DeleteDC(memDC);
            ReleaseDC(hWnd, hdc);
            // TODO: 更新颜色选择UI
        }
    }
}

void SetPixelData(int x, int y, COLORREF color, bool recordChange) {
    if (!g_state.hBitmap || x < 0 || x >= g_state.tgaHeader.width || y < 0 || y >= g_state.tgaHeader.height) {
        return;
    }

    // 获取旧颜色（如果需要记录更改）
    COLORREF oldColor = 0;
    if (recordChange) {
        HDC hdc = GetDC(g_state.hWnd);
        HDC memDC = CreateCompatibleDC(hdc);
        HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
        oldColor = GetPixel(memDC, x, y);
        SelectObject(memDC, oldBitmap);
        DeleteDC(memDC);
        ReleaseDC(g_state.hWnd, hdc);
    }

    // 更新HBITMAP以便立即显示
    HDC hdc = GetDC(g_state.hWnd);
    HDC memDC = CreateCompatibleDC(hdc);
    HBITMAP oldBitmap = (HBITMAP)SelectObject(memDC, g_state.hBitmap);
    SetPixel(memDC, x, y, color);
    SelectObject(memDC, oldBitmap);
    DeleteDC(memDC);
    ReleaseDC(g_state.hWnd, hdc);

    // 更新底层的tgaData
    uint8_t r = GetRValue(color);
    uint8_t g = GetGValue(color);
    uint8_t b = GetBValue(color);

    int bytesPerPixel = g_state.tgaHeader.bitsPerPixel / 8;
    int index = (y * g_state.tgaHeader.width + x) * bytesPerPixel;
    
    // TGA通常是BGR顺序
    if ((size_t)(index + 2) < g_state.tgaData.size()) {
        g_state.tgaData[index] = b;
        g_state.tgaData[index + 1] = g;
        g_state.tgaData[index + 2] = r;
    }
    
    // 记录更改
    if (recordChange) {
        RecordPixelChange(x, y, oldColor, color);
    }
}

void SetLanguage(Language lang) {
    g_state.currentLanguage = lang;
    if (lang == LANG_ZH) {
        S = &g_stringsZH;
    } else {
        S = &g_stringsEN;
    }
}

void UpdateUIForLanguageChange() {
    // 销毁并重建工具栏
    if (g_state.hWndToolbar) {
        DestroyWindow(g_state.hWndToolbar);
    }
    InitToolbar(g_state.hWnd);

    // 更新窗口标题和其他静态文本
    UpdateWindowTitle();
    SendMessage(g_state.hWndStatus, SB_SETTEXT, 0, (LPARAM)S->szReady);
    
    // 更新文件列表列标题
    LVCOLUMNW lvc;
    memset(&lvc, 0, sizeof(LVCOLUMNW));
    lvc.mask = LVCF_TEXT;
    lvc.pszText = (LPWSTR)S->szTgaFiles;
    SendMessage(g_state.hWndFileList, LVM_SETCOLUMNW, 0, (LPARAM)&lvc);

    // 刷新文件列表以更新".."
    RefreshFileList();

    // 触发重绘
    InvalidateRect(g_state.hWnd, NULL, TRUE);
    UpdateWindow(g_state.hWnd);
}

void InitAccelerators() {
    // 加速器表在资源文件中定义，这里不需要额外初始化
}

// 初始化RGB222颜色选择面板（不再需要子窗口）
void InitColorPanel(HWND hWnd) {
    (void)hWnd; // 避免未使用参数警告
    g_state.hWndColorPanel = nullptr; // 不再使用子窗口
}

// 记录像素更改
void RecordPixelChange(int x, int y, COLORREF oldColor, COLORREF newColor) {
    // 清空重做栈
    g_state.redoStack.clear();
    
    // 添加到撤销栈
    PixelChange change = {x, y, oldColor, newColor};
    g_state.undoStack.push_back(change);
    
    // 限制撤销栈大小
    if ((int)g_state.undoStack.size() > g_state.maxUndoLevels) {
        g_state.undoStack.erase(g_state.undoStack.begin());
    }
    
    UpdateUndoRedoButtons();
}

// 撤销操作
void Undo() {
    if (g_state.undoStack.empty()) return;
    
    // 获取最后一个更改
    PixelChange change = g_state.undoStack.back();
    g_state.undoStack.pop_back();
    
    // 恢复旧颜色（不记录更改）
    SetPixelData(change.x, change.y, change.oldColor, false);
    
    // 添加到重做栈
    g_state.redoStack.push_back(change);
    
    // 更新按钮状态
    UpdateUndoRedoButtons();
    
    // 重绘整个精灵
    InvalidateRect(g_state.hWnd, &g_state.rcSpriteView, FALSE);
}

// 重做操作
void Redo() {
    if (g_state.redoStack.empty()) return;
    
    // 获取最后一个重做操作
    PixelChange change = g_state.redoStack.back();
    g_state.redoStack.pop_back();
    
    // 恢复新颜色（不记录更改）
    SetPixelData(change.x, change.y, change.newColor, false);
    
    // 添加回撤销栈
    g_state.undoStack.push_back(change);
    
    // 更新按钮状态
    UpdateUndoRedoButtons();
    
    // 重绘整个精灵
    InvalidateRect(g_state.hWnd, &g_state.rcSpriteView, FALSE);
}

// 更新撤销/重做按钮状态
void UpdateUndoRedoButtons() {
    // 启用/禁用撤销按钮
    SendMessage(g_state.hWndToolbar, TB_ENABLEBUTTON, 1015,
                g_state.undoStack.empty() ? FALSE : TRUE);
    
    // 启用/禁用重做按钮
    SendMessage(g_state.hWndToolbar, TB_ENABLEBUTTON, 1016,
                g_state.redoStack.empty() ? FALSE : TRUE);
}

// RGB6转RGB24
COLORREF ConvertRgb6ToRgb24(uint8_t rgb6) {
    // RGB222格式：2位每通道，总共6位
    uint8_t r = ((rgb6 & 0x03) << 6) | ((rgb6 & 0x03) << 4) | ((rgb6 & 0x03) << 2) | (rgb6 & 0x03);
    uint8_t g = (((rgb6 & 0x0C) >> 2) << 6) | (((rgb6 & 0x0C) >> 2) << 4) | (((rgb6 & 0x0C) >> 2) << 2) | ((rgb6 & 0x0C) >> 2);
    uint8_t b = (((rgb6 & 0x30) >> 4) << 6) | (((rgb6 & 0x30) >> 4) << 4) | (((rgb6 & 0x30) >> 4) << 2) | ((rgb6 & 0x30) >> 4);
    return RGB(r, g, b);
}