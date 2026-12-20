/* Bank 1 draw_player_hud_sprites. The active life is not a medal.
   The GT playfield begins at x=16. NES x=$10/$c0 and spacing $0c
   project to x=24/112 and six columns between 4x8 tiles. */
static void hud(void)
{
    byte player=partner;
    rect_fill(0x0800,0,0x08a0);
    if(demo){
        HUD_TEXT(62,0,0x34,"DEMO PLAY");
        return;
    }
    do{
        byte n=lives>4?4:lives?lives-1:0;
        unsigned dst=player?0x0870:0x0818;
        unsigned ink=player?0x0700:0x3000;
        while(n--){
            byte i=4;
            const byte *p=hudTiles;
            do{SYS_VDrawBits(ink,*p++,(char *)dst++);}while(--i);
            dst+=2;
        }
    }while(player--);
}
