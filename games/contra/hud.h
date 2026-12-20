/* Bank 1 draw_player_hud_sprites. The active life is not a medal.
   The GT playfield begins at x=16. NES x=$10/$c0 and spacing $0c
   project to x=24/112 and six columns between 4x8 tiles. */
static void hud(void)
{
    byte player=demo||partner;
    rect_fill(0x0800,0,0x08a0);
    do{
        byte n=demo||!lives||lives>=5?4:lives-1;
        unsigned dst=player?0x0870:0x0818;
        unsigned ink=player?0x0700:0x3000;
        const byte *p=hudTiles;
        while(n--){
            byte i=4;
            if(!demo&&lives)p=hudTiles+16;
            do{SYS_VDrawBits(ink,*p++,(char *)dst++);}while(--i);
            dst+=2;
        }
    }while(player--);
}
