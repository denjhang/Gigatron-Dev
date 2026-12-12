#ifndef GIGATRON_GUI_H
#define GIGATRON_GUI_H

#include <windows.h>
#include <stdint.h> // For uint8_t, uint16_t
#include "gigatron_emu.h" // Include gigatron_emu.h for GigatronState definition

// Structure to hold the data for one channel to be displayed in the GUI
typedef struct {
    uint16_t osc;  // 振荡器相位
    uint16_t key;  // 频率步进值
    uint8_t wavX;  // 波形选择
    uint8_t wavA;  // 波形幅度
} GigatronGuiChannelData;

// Structure to hold the overall GUI state
typedef struct {
    HWND hWnd; // Window handle
    HANDLE hThread; // GUI thread handle
    HANDLE hUpdateEvent; // Event to signal GUI update
    CRITICAL_SECTION cs; // Critical section for data access
    GigatronGuiChannelData channels[4]; // Data for 4 channels
    volatile BOOL running; // Flag to control GUI thread loop
} GigatronGuiState;

// Function prototypes
void gigatron_gui_init(GigatronGuiState* gui_state);
void gigatron_gui_create_window(GigatronGuiState* gui_state);
void gigatron_gui_update_data(GigatronGuiState* gui_state, const GigatronState* emu_state);
void gigatron_gui_close(GigatronGuiState* gui_state);

#endif // GIGATRON_GUI_H