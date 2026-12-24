#include "bank.h"
#include <assert.h>

int main(void)
{
    static const unsigned char expected[] = {
        0x3c,0x7c,0xbc,0xfc,0x2c,0x6c,0xac,0xec,
        0x1c,0x5c,0x9c,0xdc,0x0c,0x4c,0x8c,0xcc
    };
    int i, j;
    for (i=0;i<16;i++) {
        for (j=0;j<256;j++) {
            unsigned char c = r3_ctrl(i,j);
            assert(r3_bank(c)==i);
            assert((c & 240)==(expected[i] & 240));
            assert((c & 15)==((j & 12) ? (j & 12) : 12));
        }
    }
    return 0;
}
