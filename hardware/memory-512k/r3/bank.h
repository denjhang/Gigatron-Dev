/* R3 only. Supply a bank in 0..15. No hardware access in these helpers.
   Use at a transaction boundary. The low two control bits are cleared. */
#ifndef GIGATRON_MEMORY_512K_R3_H
#define GIGATRON_MEMORY_512K_R3_H
static unsigned char r3_bank(unsigned char ctrl)
{
    return (ctrl >> 6) | (((ctrl ^ 0x30) >> 2) & 12);
}

/* Pass 0x0c to deselect both cards, 0x08 for SD0 or 0x04 for SD1.
   Invalid both-selected encoding is mapped to idle, never to AUX. */
static unsigned char r3_ctrl(unsigned char bank, unsigned char select_bits)
{
    unsigned char ss = select_bits & 12;
    return ((bank & 3) << 6) | (((bank ^ 12) & 12) << 2) | (ss ? ss : 12);
}
#endif
