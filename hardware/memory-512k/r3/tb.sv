`timescale 1ns/1ps
// Timed event simulation at Gigatron RAM socket. /CS tied low. Inputs generated here, not measured.
module tb #(parameter real G2=15,G3=15,G6=15,CO=8,CF=2.5,AP=20);
reg [15:0] a=0;
reg oe=1,we=1,m0=0,m1=0,mx=0,i0=1,i1=0;
wire stdn,auxn,pa,sck,ss0,ss1,mosi,p0,wer,oer,oep,sclk,dev0,dev1;
wire [3:0] bank;
wire [3:0] ra;
U2 #(G2,CO,CF,AP) ctrlgal(stdn,pa,m1,m0,a[4],a[3],a[2],a[1],a[0],oe,we,mx,
 stdn,auxn,sck,ss1,ss0,p0,wer,oer,oep,sclk);

// B2 passes through U5.7 -- U5.14 with U5 absent. B3 uses the old /ZPBANK trace.
U3 #(G3,CO,CF,AP) bankgal(stdn,a[5],a[6],a[7],a[13],a[8],a[9],a[11],a[10],a[12],a[14],a[15],a[4],
 pa,mosi,bank[0],bank[1],bank[2],bank[3],dev0,dev1);
U6 #(G6,CO,CF,AP) fastgal(a[15],a[7],a[8],a[9],a[10],a[11],a[12],a[13],a[14],bank[3],
 bank[0],bank[1],bank[2],1'bz,1'bz,1'bz,ra[3],ra[2],ra[1],ra[0]);
wire [18:0] addr={ra,a[14:0]};
reg [7:0] ram[0:524287];
reg [7:0] data,captured;
reg illegal=0;
wire [7:0] port_bits={bank[1:0],i1,i0,3'b000,p0};
wire [7:0] #42 port_q=port_bits;
wire #53 enabled=!oep;
wire [7:0] #55 ram_q=ram[addr];
wire #25 read_en=!oer;
reg guarded=0,badcase=0;
integer writes=0,reads=0,accesses=0,hazards=0;
real wstart,changed,valid_data,last_end,prev_start;
real last_a,last_std;
always @(a) last_a=$realtime;
always @(negedge stdn) last_std=$realtime;
always @(posedge stdn) if(!badcase && last_std>0)begin
 if($realtime-last_std<6 || $realtime-last_a<10)$fatal(1,"STD clock or setup");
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

function automatic [15:0] code(input [3:0] i);
 code={8'h00,i[1:0],~i[3:2],4'hc};
endfunction
initial begin
 #1200;
 cmd(16'h007f);cmd(16'h007c);
 if(bank!==1||{ss1,ss0,sck}!==3'b110)$fatal(1,"startup");
 for(b=0;b<16;b=b+1)begin
  cmd(code(b));
  if(bank!==b[3:0])$fatal(1,"select");
  cmd(16'h0010);cmd(16'h0000);cmd(16'hc0f0);
  if(bank!==b[3:0])$fatal(1,"aux changed bank");
  a=16'h8800;#160;
  for(j=0;j<4;j=j+1)wr(16'h8800+j,8'h40+b*4+j);
 end
 for(b=0;b<16;b=b+1)begin
  cmd(code(b));
  for(j=0;j<4;j=j+1)rd(16'h8800+j,8'h40+b*4+j);
  cmd(16'h007c);rd(16'h8800,8'h44);
  cmd(code(b));rd(16'h8800,8'h40+b*4);
  cmd(code(15-b));rd(16'h8800,8'h40+(15-b)*4);
  cmd(code(b));rd(16'h8800,8'h40+b*4);
  a=16'h0080;#160;if(addr!==19'h00080)$fatal(1,"ZP moved");
  a=16'h8080;#160;if(addr!==((b<<15)|128))$fatal(1,"high ZP moved");
  for(k=32768;k<65536;k=k+1)begin
   a=k;#160;
   if(addr!==((b<<15)|(k&32767)))$fatal(1,"address");
   accesses=accesses+1;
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
 $display("A15 to RAM data %0.2f ns; 32 single-byte updates followed by immediate read PASS",$realtime-start);
 #100;

 m0=1;m1=0;mx=1;
 for(b=0;b<16;b=b+1)begin
  cmd(code(b)-4);if(sck!==0)$fatal(1,"idle");
  cmd((code(b)-3)|16'h8000);port_read({b[1:0],6'h11});
  if(bank!==b[3:0]||{mosi,sck,ss1,ss0}!==4'b1110)$fatal(1,"SD0");
  cmd(code(b));cmd(code(b)-7);port_read({b[1:0],6'h10});
  if(bank!==b[3:0]||{mosi,sck,ss1,ss0}!==4'b0101)$fatal(1,"SD1");
  cmd(code(b)+1);port_read({b[1:0],6'h11});
  if(bank!==b[3:0]||{sck,ss1,ss0}!==3'b111)$fatal(1,"MISOX");
  a=16'h8000;#120;
  if(port_driving!==0||ram_driving!==1)$fatal(1,"turnaround");
 end
 cmd(16'h007f);cmd(16'h007c);if(bank!==1)$fatal(1,"reset");
 if(writes!=64||reads!=129)$fatal(1,"transaction count");
 $display("PASS G2=%0.1f G3=%0.1f CO=%0.1f G6=%0.1f writes=%0d reads=%0d addresses=%0d SD0/SD1/MISOX/AUX/fixed-ZP",G2,G3,CO,G6,writes,reads,accesses);
 // Negative control: release address before the delayed bank clock arrives.
 badcase=1;failures=0;
 for(j=0;j<=20;j=j+1)begin
   a=16'h000c;oe=0;#60;we=0;#80;we=1;#(j+0.25);a=16'h003c;#50;
   if(bank!==12)failures=failures+1;
 end
 if(failures!=G2)$fatal(1,"early address guard");
 $display("EXPECTED RISK early A5:A4 captured next bank in %0d offsets",failures);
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
