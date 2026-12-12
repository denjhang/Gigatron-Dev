#include "gigatron_gui.h"
#include "gigatron_emu.h" // For GigatronState
#include <stdio.h> // For sprintf
#include <process.h> // For _beginthreadex

#define WINDOW_CLASS_NAME "GigatronEmulatorGUI"
#define WINDOW_TITLE "Gigatron Emulator Registers"
#define LINE_HEIGHT 20
#define MARGIN 10
#define GUI_FPS 60 // Target GUI frame rate

// Global pointer to GUI state for the window procedure
static GigatronGuiState* g_gui_state = NULL;

// Window Procedure for the GUI window
LRESULT CALLBACK WindowProc(HWND hWnd, UINT uMsg, WPARAM wParam, LPARAM lParam) {
    switch (uMsg) {
        case WM_CREATE: {
            // Store the GigatronGuiState pointer in the window's user data
            CREATESTRUCT* pCreate = (CREATESTRUCT*)lParam;
            SetWindowLongPtr(hWnd, GWLP_USERDATA, (LONG_PTR)pCreate->lpCreateParams);
            g_gui_state = (GigatronGuiState*)pCreate->lpCreateParams;
            break;
        }
        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hWnd, &ps);

            // Get the GUI state
            GigatronGuiState* gui_state = (GigatronGuiState*)GetWindowLongPtr(hWnd, GWLP_USERDATA);
            if (gui_state == NULL) {
                EndPaint(hWnd, &ps);
                break;
            }

            // Double buffering setup
            RECT clientRect;
            GetClientRect(hWnd, &clientRect);
            int clientWidth = clientRect.right - clientRect.left;
            int clientHeight = clientRect.bottom - clientRect.top;

            HDC hdcMem = CreateCompatibleDC(hdc);
            HBITMAP hbmMem = CreateCompatibleBitmap(hdc, clientWidth, clientHeight);
            HBITMAP hbmOld = (HBITMAP)SelectObject(hdcMem, hbmMem);

            // Clear the background of the memory DC
            FillRect(hdcMem, &clientRect, (HBRUSH)(COLOR_WINDOW + 1));

            // Display channel register values
            EnterCriticalSection(&gui_state->cs); // Protect access to shared data
            for (int i = 0; i < 4; i++) {
                char buffer[256];
                // Each channel displays: "Channel X:", "  KEY: %u", "  WAVX: %u", "  WAVA: %u"
                // So, 4 lines per channel.
                int y_pos = MARGIN + i * 4 * LINE_HEIGHT;

                sprintf(buffer, "Channel %d:", i);
                TextOut(hdcMem, MARGIN, y_pos, buffer, (int)strlen(buffer));

                // OSC is no longer displayed
                // sprintf(buffer, "  OSC: %u", gui_state->channels[i].osc);
                // TextOut(hdcMem, MARGIN, y_pos + LINE_HEIGHT, buffer, (int)strlen(buffer));

                sprintf(buffer, "  KEY: %u", gui_state->channels[i].key);
                TextOut(hdcMem, MARGIN, y_pos + LINE_HEIGHT, buffer, (int)strlen(buffer)); // Adjusted y_pos

                sprintf(buffer, "  WAVX: %u", gui_state->channels[i].wavX);
                TextOut(hdcMem, MARGIN, y_pos + 2 * LINE_HEIGHT, buffer, (int)strlen(buffer)); // Adjusted y_pos

                sprintf(buffer, "  WAVA: %u", gui_state->channels[i].wavA);
                TextOut(hdcMem, MARGIN, y_pos + 3 * LINE_HEIGHT, buffer, (int)strlen(buffer)); // Adjusted y_pos
            }
            LeaveCriticalSection(&gui_state->cs);

            // Blit the memory DC to the screen
            BitBlt(hdc, 0, 0, clientWidth, clientHeight, hdcMem, 0, 0, SRCCOPY);

            // Clean up memory DC
            SelectObject(hdcMem, hbmOld);
            DeleteObject(hbmMem);
            DeleteDC(hdcMem);

            EndPaint(hWnd, &ps);
            break;
        }
        case WM_DESTROY:
            PostQuitMessage(0);
            break;
        default:
            return DefWindowProc(hWnd, uMsg, wParam, lParam);
    }
    return 0;
}

// GUI thread function
static unsigned __stdcall GuiThread(void* arg) {
    GigatronGuiState* gui_state = (GigatronGuiState*)arg;
    g_gui_state = gui_state; // Set global pointer for WindowProc

    WNDCLASSEX wc = {0};
    wc.cbSize = sizeof(WNDCLASSEX);
    wc.lpfnWndProc = WindowProc;
    wc.hInstance = GetModuleHandle(NULL);
    wc.hCursor = LoadCursor(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = WINDOW_CLASS_NAME;

    if (!RegisterClassEx(&wc)) {
        fprintf(stderr, "Failed to register window class.\n");
        return 1;
    }

    // Calculate adaptive window size
    // Each channel displays 4 lines (Title, KEY, WAVX, WAVA)
    int required_height = MARGIN + 4 * 4 * LINE_HEIGHT + MARGIN; // 4 channels * 4 lines/channel + 2*MARGIN
    int required_width = 2 * MARGIN + 200; // A reasonable width to fit "Channel X: KEY: XXX, WAVX: XXX, WAVA: XXX"

    gui_state->hWnd = CreateWindowEx(
        0,
        WINDOW_CLASS_NAME,
        WINDOW_TITLE,
        WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        CW_USEDEFAULT, CW_USEDEFAULT, required_width, required_height,
        NULL, NULL, GetModuleHandle(NULL), gui_state // Pass gui_state as lpParam
    );

    if (!gui_state->hWnd) {
        fprintf(stderr, "Failed to create window.\n");
        return 1;
    }

    // Adjust window size to fit client area
    RECT clientRect, windowRect;
    GetClientRect(gui_state->hWnd, &clientRect);
    GetWindowRect(gui_state->hWnd, &windowRect);

    int diffWidth = (windowRect.right - windowRect.left) - clientRect.right;
    int diffHeight = (windowRect.bottom - windowRect.top) - clientRect.bottom;

    SetWindowPos(gui_state->hWnd, NULL, 0, 0, required_width + diffWidth, required_height + diffHeight, SWP_NOMOVE | SWP_NOZORDER);


    MSG msg = {0};
    gui_state->running = TRUE;

    // For 60 FPS lock
    LARGE_INTEGER frequency;
    QueryPerformanceFrequency(&frequency);
    LONGLONG last_frame_time = 0;
    LONGLONG target_frame_interval = frequency.QuadPart / GUI_FPS; // Ticks per frame

    while (gui_state->running) {
        // Process messages
        if (PeekMessage(&msg, NULL, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) {
                gui_state->running = FALSE;
                break;
            }
            TranslateMessage(&msg);
            DispatchMessage(&msg);
        } else {
            // GUI frame rate limiting
            LARGE_INTEGER current_time;
            QueryPerformanceCounter(&current_time);

            if (current_time.QuadPart - last_frame_time >= target_frame_interval) {
                // Check for update event and repaint
                if (WaitForSingleObject(gui_state->hUpdateEvent, 0) == WAIT_OBJECT_0) {
                    InvalidateRect(gui_state->hWnd, NULL, FALSE); // Force repaint, don't erase background
                }
                last_frame_time = current_time.QuadPart;
            } else {
                // Sleep for a short duration to avoid busy-waiting
                Sleep(1);
            }
        }
    }

    UnregisterClass(WINDOW_CLASS_NAME, GetModuleHandle(NULL));
    return 0;
}

// Initialize GUI state and start GUI thread
void gigatron_gui_init(GigatronGuiState* gui_state) {
    InitializeCriticalSection(&gui_state->cs);
    gui_state->hUpdateEvent = CreateEvent(NULL, FALSE, FALSE, NULL); // Auto-reset, initially non-signaled
    gui_state->running = FALSE; // Will be set to TRUE in GuiThread
    gui_state->hThread = (HANDLE)_beginthreadex(NULL, 0, GuiThread, gui_state, 0, NULL);
    if (!gui_state->hThread) {
        fprintf(stderr, "Failed to create GUI thread.\n");
        DeleteCriticalSection(&gui_state->cs);
        CloseHandle(gui_state->hUpdateEvent);
    }
}

// Update GUI data and signal repaint
void gigatron_gui_update_data(GigatronGuiState* gui_state, const GigatronState* emu_state) {
    EnterCriticalSection(&gui_state->cs);
    for (int i = 0; i < 4; i++) {
        // gui_state->channels[i].osc = emu_state->ch[i].osc; // OSC is no longer displayed
        gui_state->channels[i].key = emu_state->ch[i].key;
        gui_state->channels[i].wavX = emu_state->ch[i].wavX;
        gui_state->channels[i].wavA = emu_state->ch[i].wavA;
    }
    LeaveCriticalSection(&gui_state->cs);

    // Signal the GUI thread to repaint
    SetEvent(gui_state->hUpdateEvent);
}

// Close GUI window and terminate thread
void gigatron_gui_close(GigatronGuiState* gui_state) {
    if (gui_state->hWnd) {
        PostMessage(gui_state->hWnd, WM_CLOSE, 0, 0); // Request window close
    }
    if (gui_state->hThread) {
        gui_state->running = FALSE; // Signal thread to exit
        SetEvent(gui_state->hUpdateEvent); // Wake up thread if waiting
        WaitForSingleObject(gui_state->hThread, INFINITE); // Wait for thread to terminate
        CloseHandle(gui_state->hThread);
    }
    if (gui_state->hUpdateEvent) {
        CloseHandle(gui_state->hUpdateEvent);
    }
    DeleteCriticalSection(&gui_state->cs);
}