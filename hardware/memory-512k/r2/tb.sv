`timescale 1ns/1ps
// Timed event simulation at Gigatron RAM socket. /CS tied low. Inputs generated here, not measured.
module tb #(parameter real G2=15,G3=15,G5=15,G6=15,CO=8,CF=2.5,AP=20);
reg [15:0] a=0;
reg oe=1,we=1,m0=0,m1=0,mx=0,i0=1,i1=0;
wire stdn,auxn,pa,sck,ss0,ss1,mosi,p0,wer,oer,oep,sclk,zpn,dev0,dev1,ben,fs;
wire [1:0] bank;
wire [3:0] ra,n,old_ra;
U2 #(G2,CO,CF,AP) ctrlgal(stdn,pa,m1,m0,a[4],a[3],a[2],a[1],a[0],oe,we,mx,
 stdn,auxn,sck,ss1,ss0,p0,wer,oer,oep,sclk);
U3 #(G3,CO,CF,AP) bankgal(stdn,a[5],a[6],a[7],a[13],a[8],a[9],a[11],a[10],a[12],a[14],a[15],a[4],
 pa,mosi,bank[0],bank[1],fs,ben,zpn,dev0,dev1);
U5 #(G5,CO,CF,AP) extgal(auxn,a[12],a[13],a[14],a[15],fs,ben,bank[0],bank[1],a[0],a[1],stdn,
 old_ra[3],old_ra[2],old_ra[1],old_ra[0],n[3],n[2],n[1],n[0]);
U6 #(G6,CO,CF,AP) fastgal(a[15],a[7],a[8],a[9],a[10],a[11],a[12],a[13],a[14],zpn,
 bank[0],bank[1],n[0],n[1],n[2],n[3],ra[3],ra[2],ra[1],ra[0]);
wire [18:0] addr={ra,a[14:0]};
reg [7:0] ram[0:524287];
reg [7:0] data,captured;
reg illegal=0;
wire [7:0] port_bits={bank,i1,i0,3'b000,p0};
wire [7:0] #42 port_q=port_bits;
wire #53 enabled=!oep;
wire [7:0] #55 ram_q=ram[addr];
wire #25 read_en=!oer;
reg guarded=0,badcase=0;
integer writes=0,reads=0,accesses=0,hazards=0;
real wstart,changed,valid_data,last_end,prev_start;
real last_a,last_fs,last_std,last_aux,last_ar,ar_low;
wire ar_req=(!stdn && a[0] && a[1]);
always @(a) last_a=$realtime;
always @(fs) last_fs=$realtime;
always @(negedge stdn) last_std=$realtime;
always @(negedge auxn) last_aux=$realtime;
always @(posedge ar_req) ar_low=$realtime;
always @(negedge ar_req) begin
 if(!badcase && ar_low>0 && $realtime-ar_low<15)$fatal(1,"AR width");
 last_ar=$realtime;
end
always @(posedge stdn) if(!badcase && last_std>0)begin
 if($realtime-last_std<6 || $realtime-last_a<10)$fatal(1,"STD clock or setup");
end
always @(posedge auxn) if(!badcase && last_aux>0)begin
 if($realtime-last_aux<6 || $realtime-last_a<10 || $realtime-last_fs<10 ||
    $realtime-last_ar<10)$fatal(1,"AUX clock, setup or AR recovery");
end
always @(addr) begin
 changed=$realtime;
 if(wer===0 && !badcase)$fatal(1,"address changes while writing");
end
always @(data) valid_data=$realtime;
always @(negedge wer) begin
 if(guarded&&!badcase)$fatal(1,"write during CTRL");
 if(!badcase && ($realtime-changed<0 || $realtime-prev_start<55))$fatal(1,"tAS or tWC");
 wstart=$realtime; prev_start=wstart;
end
always @(posedge wer) if(wstart>0 && !badcase) begin
 if($realtime-wstart<40 || $realtime-changed<50 || $realtime-valid_data<25 || oer!==1 || oep!==1)
    $fatal(1,"write end failed wp=%0.2f aw=%0.2f dw=%0.2f",$realtime-wstart,$realtime-changed,$realtime-valid_data);
 ram[addr]=data;last_end=$realtime;writes=writes+1;
end
task automatic cmd(input [15:0] word);
begin
 guarded=1;
 a=word;oe=0;#55;we=0;#65;
 if(stdn!==!(|word[3:2]) || auxn!==(word[3:0]!=0))$fatal(1,"CTRL decode");
 if(word[3:0]==0 && {dev1,dev0}!=={word[7:4]!=1,word[7:4]!=0})$fatal(1,"aux device");
 #15;we=1;#25;guarded=0;
end
endtask
task automatic wr(input [15:0] index,input [7:0] value);
begin
 oe=1;a=index;#55;data=value;#5;we=0;#80;we=1;#20;
 if(last_end<=0 || $realtime-last_end>20)$fatal(1,"missing write");
end
endtask
task automatic rd(input [15:0] index,input [7:0] value);
begin
 a=index;oe=0;#70.001; // Observe after events at exactly 70ns have settled.
 if(wer!==1 || read_en!==1 || enabled!==0 || ram_q!==value)$fatal(1,"RAM read %h got %h wanted %h",addr,ram_q,value);
 reads=reads+1;#89.999;
end
endtask
task automatic port_read(input [7:0] want);
begin
 a=0;oe=0;#100;
 if(enabled!==1 || read_en!==0 || port_q!==want)$fatal(1,"port read %h wanted %h",port_q,want);
 #60;
end
endtask
// Independent extreme delays to flag possible overlap, not actual loading/current.
wire #(5,20) ram_driving=(!oer && wer);
wire #(53,53) port_driving=!oep;
integer b,j,k,failures;
real start,delta;
initial begin
 if($test$plusargs("wave"))begin $dumpfile("boundary.vcd");$dumpvars(1,tb);end
 #1200;
 cmd(16'h007f);cmd(16'h007c);
 if(n!==0||bank!==1||zpn!==1||{ss1,ss0}!==3)$fatal(1,"power on");
 for(b=0;b<16;b=b+1)begin
  cmd((b<<12)|16'hf0);cmd(16'h003c);
  if(n!==b[3:0] || bank!==0)$fatal(1,"bank select");
  cmd(16'h0010);cmd(16'h0000);
  if(n!==b[3:0])$fatal(1,"H3 clobbered N");
  a=16'h8800;#160;
  for(j=0;j<4;j=j+1)wr(16'h8800+j,8'h40+b*4+j);
 end
 for(b=0;b<16;b=b+1)begin
  cmd((b<<12)|16'hf0);cmd(16'h003c);
  for(j=0;j<4;j=j+1)rd(16'h8800+j,8'h40+b*4+j);
  cmd(16'h007c);rd(16'h8800,8'h44);
  cmd(16'h003c);rd(16'h8800,8'h40+b*4);
  // Change N directly with B already at 0, then read without an extra CTRL.
  cmd(((15-b)<<12)|16'hf0);rd(16'h8800,8'h40+(15-b)*4);
  cmd((b<<12)|16'hf0);rd(16'h8800,8'h40+b*4);
  if(!$test$plusargs("wave"))begin
   for(k=32768;k<65536;k=k+1)begin
    a=k;#160;if(ra!==old_ra || addr!==((b<<15)|(k&32767)))$fatal(1,"address");accesses=accesses+1;
   end
  end
 end
 // Isolate the slow A15 -> U6 A18..15 -> SRAM data transition.
 rd(16'h0800,8'h40);
 start=$realtime;a=16'h8800;
 fork : readlimit
   begin wait(ram_q===8'h7c); end
   begin #101;$fatal(1,"bank read timeout");end
 join_any
 disable readlimit;
 if($realtime-start!=G6+55)$fatal(1,"bank read delay");
 $display("A15 to RAM data %0.2f ns; 32 direct N updates followed by immediate read PASS",$realtime-start);
 #100;
 cmd(16'h001c);a=16'h0080;#160;if(addr!==19'h78080)$fatal(1,"zp low");
 a=16'h8080;#160;if(addr!==19'h00080)$fatal(1,"zp high");
 a=16'h8100;#160;if(addr!==19'h78100)$fatal(1,"zp end");
 m0=1;m1=0;mx=1;
 cmd(16'h8039);port_read(8'h11);if({mosi,sck,ss1,ss0}!==4'b1110)$fatal(1,"sd0");
 cmd(16'h0035);port_read(8'h10);if({mosi,sck,ss1,ss0}!==4'b0101)$fatal(1,"sd1");
 cmd(16'h002d);port_read(8'h11);if({sck,ss1,ss0}!==3'b011)$fatal(1,"CPOL");
 if(n!==15)$fatal(1,"SPI clobbered N");
 start=$realtime;a=16'h8000;#120;
 if(port_driving!==0||ram_driving!==1)$fatal(1,"turnaround");
 cmd(16'h007f);cmd(16'h007c);if(n!==0||bank!==1)$fatal(1,"reset");
 cmd(16'hc0f0);cmd(16'h003f);if(n!==0)$fatal(1,"other reset");
 if(writes!=64||reads!=129)$fatal(1,"transaction count");
 $display("PASS G2=%0.1f G3=%0.1f G5=%0.1f G6=%0.1f writes=%0d reads=%0d addresses=%0d SD0/SD1/MISOX/CPOL/ZP/reset",G2,G3,G5,G6,writes,reads,accesses);
 // Deliberately change A15:12 before delayed /AUXCTRL reaches U5.
 badcase=1;failures=0;
 for(j=0;j<=20;j=j+1)begin
   a=16'hc0f0;oe=0;#60;we=0;#80;we=1;#(j+0.25);a=16'h30f0;#50;
   if(n!==12)failures=failures+1;
 end
 if(failures!=G2)$fatal(1,"early-address negative control");
 $display("EXPECTED RISK early A15:12 captured next word in %0d of 21 offsets (0.25..20.25ns)",failures);
 // Data instability after /WE but before delayed /WERAM. Use a fresh address.
 failures=0;
 for(j=0;j<=20;j=j+1)begin
   oe=1;a=16'h4321;data=8'ha5;#65;we=0;#80;we=1;#(j+0.25);data=8'h5a;#50;
   if(captured!==8'ha5)failures=failures+1;
 end
 if(failures!=G2)$fatal(1,"early-data negative control");
 $display("EXPECTED RISK early write data changed before /WERAM release in %0d of 21 offsets",failures);
 illegal=1;
 // Native CTRL with illegal next instruction: /OE released 25 ns before /WE.
 a=16'h007c;oe=0;#60;we=0;#55;oe=1;#25;we=1;#50;
 if(hazards!=1)$fatal(1,"illegal sequence not detected");
 $finish;
end
always @(posedge ram_driving) if(port_driving===1)delta=$realtime;
always @(negedge port_driving) if(delta>0)begin
 $display("POSSIBLE OVERLAP HCT244 to RAM %0.2f ns",$realtime-delta);delta=0;
end
always @(posedge wer)captured=data;
always @(posedge wer)if(illegal && wstart>0)begin
 $display("EXPECTED RISK forbidden CTRL-to-nonread generated /WERAM low %0.2f ns",$realtime-wstart);hazards=hazards+1;
end
endmodule
