import java.io.*;
import java.lang.reflect.*;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import java.util.zip.CRC32;
import javax.imageio.ImageIO;
import javax.microedition.lcdui.*;

/** Replay either the original classes or CFR's rebuilt classes with the same inputs. */
public class AlesteReplay {
    static Class<?> game, actor;
    static Object canvas;
    static boolean english;
    static File dir;
    static Field field(String name) throws Exception {
        Field field = game.getDeclaredField(name);
        field.setAccessible(true);
        return field;
    }
    static Object get(String name) throws Exception {
        if(english) name = name.equals("z") ? "aa" :
            name.substring(0,name.length()-1)+(char)(name.charAt(name.length()-1)+1);
        return field(name).get(canvas);
    }
    static int value(String name) throws Exception { return (Integer)get(name); }
    static int number(Object object,String name) throws Exception {
        return actor.getField(name).getInt(object);
    }
    static void snap(String name) throws Exception {
        ImageIO.write(Canvas.screen.image,"png",new File(dir,name+".png"));
    }
    static long pixels() {
        CRC32 crc = new CRC32();
        for(int y=0;y<Canvas.screen.image.getHeight();y++) for(int x=0;x<Canvas.screen.image.getWidth();x++) {
            int p=Canvas.screen.image.getRGB(x,y);
            crc.update(p>>16); crc.update(p>>8); crc.update(p);
        }
        return crc.getValue();
    }
    static void trace(PrintWriter log,int frame,int button) throws Exception {
        log.print(frame+"\t"+button+"\t"+value("v")+"\t"+pixels());
        for(String f:"x y s aq ar as at au av aa ak al".split(" ")) log.print("\t"+value(f));
        for(Object a:(Object[])get("af")) {
            if(a==null || number(a,"b")==0) continue;
            log.print("\t");
            for(String f:"b w c d g h k m n o v".split(" ")) log.print(number(a,f)+",");
        }
        log.println();
    }
    static int pilot() throws Exception {
        Object ship=get("z");
        int px=number(ship,"c")>>16, py=number(ship,"d")>>16;
        for(Object a:(Object[])get("ae")) {
            if(a==null) break;
            int type=number(a,"b"), x=number(a,"c")>>16, y=number(a,"d")>>16;
            if(type!=8 && type!=9) continue;
            if(type==8 && y<45) return x>64 && px>30 ? 52 : x<=64 && px<98 ? 54 : 0;
            int dx=x-px, dy=y-py;
            int horizontal=dx<-2?-1:dx>2?1:0;
            if(type==8) return horizontal==0?0:53+horizontal;
            if(dy < -2) return 50+horizontal;
            if(dy > 2) return 56+horizontal;
            return horizontal==0?0:53+horizontal;
        }
        return 0;
    }
    static void replay(String[] args) throws Exception {
        dir=new File(args[0]);
        dir.mkdirs();
        boolean rebuilt=args[1].equals("compiled");
        english=args[2].equals("english103");
        if(english) {
            System.setProperty("screen.width","176");
            System.setProperty("screen.height","208");
        }
        Canvas.controller=Thread.currentThread();
        game=Class.forName(rebuilt?"Game":"c");
        actor=Class.forName(rebuilt?"Actor":"f");
        Class.forName(rebuilt?"AlesteMidlet":"b").newInstance();
        canvas=Display.instance.getCurrent();
        if(!Canvas.ready.await(5,TimeUnit.SECONDS)) throw new AssertionError("no splash");
        Method step=game.getDeclaredMethod("i");
        step.setAccessible(true);
        Method down=game.getMethod("keyPressed",int.class), up=game.getMethod("keyReleased",int.class);
        ((Random)get("j")).setSeed(Long.parseLong(args[3]));
        step.invoke(canvas);
        snap("splash");
        field(english?"cz":"cx").setLong(canvas,0); // skip the 2-second splash dwell
        int last=0,active=-1,prev=1,menu=0;
        PrintWriter log=new PrintWriter(new File(dir,"frames.tsv"),"UTF-8");
        log.println("frame\tkey\tstate\tcrc\tscroll\tspeed\tevent\tscore\tpower\tstock\tweapon\trank\tenergy\tlimit\tprimary\tsecondary\tactors(type,id,x,y,vx,vy,animation,rx,ry,timer,phase)");
        for(int i=0;i<Integer.parseInt(args[4])+150;i++) {
            int state=value("v");
            int key=0;
            if(state==20 && ++menu==36) { snap("menu"); key=53; }
            if(state==30 || state==32) {
                ++active;
                if(state==30 && args.length>5) {
                    if(args[5].equals("turn")) {
                        if(active>=40 && active<49) key=52;
                        if(active>=54 && active<68) key=54;
                    } else key=pilot();
                }
                if(active==Integer.parseInt(args[4])) break;
                if(active==40 || active==100 || active==180) snap("stage"+active);
            }
            if(key!=last) {
                if(last!=0) up.invoke(canvas,last);
                if(key!=0) down.invoke(canvas,key);
                last=key;
            }
            step.invoke(canvas);
            trace(log,i,key);
            if(active==39 || active==47 || active==52 || active==64 || active==70) snap("turn"+active);
            if(active>0 && (value("at")!=prev || (prev==1 && value("au")==2 && value("av")==800))) { prev=value("at"); snap("weapon"+prev+"-"+i); }
        }
        log.close();
        if(active<40) throw new AssertionError("gameplay did not start, state "+value("v"));
        System.out.println(args[2]+" "+args[1]+" stage steps "+active);
    }
    public static void main(String[] args) {
        try { replay(args); System.exit(0); }
        catch(Throwable error) { error.printStackTrace(); System.exit(1); }
    }
}
