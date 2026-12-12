#include <gigatron/sys.h>
#include <gigatron/libc.h>

int main() {
    unsigned char x = 0; // 对应 GBAS 的 x = 0

    while (1) { // 对应 GBAS 的 loop: ... goto &loop
        _wait(1); // 对应 GBAS 的 wait 1，等待一个垂直消隐周期

        // poke &h0101, x
        // &h0101 是 videoTable[1] 的地址，即 scanline 0 的 VRAM 地址低字节
        //videoTable[x*2] = x;//指定y坐标以上的速度。也就是不滚动部分的速度。
        videoTable[1] = 0;
        // p = &h0111
        // &h0111 是 videoTable[0x11] (即 videoTable[17]) 的地址
        // 对应 scanline 8 的 VRAM 地址低字节
        byte *p_ptr = &videoTable[16*2+1];//此处控制滚动范围，y坐标以下部分滚动

        unsigned char x2 = x + x; // 向左滚动
        unsigned char nx2 = -x2;  // 向右滚动

        do { // 对应 GBAS 的 repeat ... until
            // poke p, nx2
            *p_ptr = nx2  ;//设定下部不滚动区域的速度，nx2为不滚动，正好抵消中间滚动速度。
            // poke p + 16, x2
            *(p_ptr + 96*2) = x2;//设定中间滚动速度，向右滚动
            // p = p + 32
            p_ptr += 256; // 每次跳过 256 条扫描线 ，必须保留，不知道作用。
        } while (p_ptr < (byte*)&videoTable[0x1D1]); // 对应 GBAS 的 until p &&>= &h01D1

        x++; // 对应 GBAS 的 inc x
    }
    return 0;
}
