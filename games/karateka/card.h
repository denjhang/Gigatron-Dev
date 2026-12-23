/* Read-only SDHC. D0 is the transmit page. Keep CS asserted for CMD18. */
#define TX ((byte*)0xd000)
#define RX ((byte*)0xd100)
static byte command_sd(byte op,unsigned sector,byte crc){
    byte j;
    SYS_ExpanderControl(0x7c);
    SYS_ExpanderControl(0x78);
    TX[0]=64+op;
    TX[1]=TX[2]=0;
    TX[3]=sector>>8;TX[4]=sector;TX[5]=crc;
    SYS_SpiExchangeBytes(RX,TX,TX+7);
    for(j=0;j<6;j++)TX[j]=255;
    for(j=0;j<32;j++){
        SYS_SpiExchangeBytes(RX,TX,TX+1);
        if(RX[0]<128)return RX[0];
    }
    return 255;
}
volatile byte sdstatus;
static void init_sd(void){
    byte n;
    fill(0xd000,255,0x180);
    fill(0xd080,255,0x180);
    SYS_SpiExchangeBytes(RX,TX,TX+10);
    sdstatus=command_sd(0,0,0x95);
    if(sdstatus!=1)return;
    for(n=0;n<64;n++){
        command_sd(55,0,1);
        sdstatus=command_sd(41,0,1);
        if(!sdstatus)break;
    }
    SYS_ExpanderControl(0x7c);
}
static void stream_sd(unsigned sector){
    byte n;
    sdstatus=command_sd(18,sector,1);
    if(!sdstatus){
        n=0;
        do{
            SYS_SpiExchangeBytes(RX,TX,TX+1);
            if(RX[0]==254)return;
        }while(--n);
        sdstatus=254;
    }
}
extern void stream_pcm(unsigned blocks);
static void pcm_sd(byte n){
    stream_sd(sectors[n]);
    if(!sdstatus){
        sync_wave();
        stream_pcm(sizes[n]);
    }
    SYS_ExpanderControl(0x7c);
}
