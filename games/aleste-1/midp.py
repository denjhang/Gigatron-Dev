"""Only the MIDP calls exercised by the original game in a deterministic replay.
The actual web check uses FreeJ2ME-Web. This offline adapter has no network,
audio, vibration or persistent storage. Platform text may differ from the web.
"""
from pathlib import Path

STUBS = {
'midlet.MIDlet': '''public class MIDlet {
    public String getAppProperty(String key) { return null; }
    public void notifyDestroyed() {}
}''',
'lcdui.Displayable': 'public class Displayable {}',
'lcdui.Display': '''public class Display {
    public static Display instance = new Display();
    public static Display getDisplay(javax.microedition.midlet.MIDlet m) { return instance; }
    Displayable current;
    public Displayable getCurrent() { return current; }
    public void setCurrent(Displayable d) { current = d; }
}''',
'lcdui.Canvas': '''public abstract class Canvas extends Displayable {
    public static final Graphics screen = new Graphics(new java.awt.image.BufferedImage(
        Integer.getInteger("screen.width",128),Integer.getInteger("screen.height",128),
        java.awt.image.BufferedImage.TYPE_INT_RGB));
    public static final java.util.concurrent.CountDownLatch ready = new java.util.concurrent.CountDownLatch(1);
    public static Thread controller;
    public abstract void paint(Graphics g);
    public int getGameAction(int code) {
        switch(code) {
        case -1: return 1;
        case -2: return 6;
        case -3: return 2;
        case -4: return 5;
        case -5: return 8;
        }
        return 0;
    }
    public void repaint() {
        // Park the real timer thread on its first splash repaint. The
        // controller invokes the same game's tick exactly once per step.
        if(Thread.currentThread()!=controller) {
            ready.countDown();
            try { new java.util.concurrent.CountDownLatch(1).await(); }
            catch(InterruptedException e) { throw new AssertionError(e); }
        }
    }
    public void serviceRepaints() {
        screen.setClip(0,0,screen.image.getWidth(),screen.image.getHeight());
        paint(screen);
    }
}''',
'lcdui.Command': 'public class Command { public Command(String s,int t,int rank) {} }',
'lcdui.CommandListener': 'public interface CommandListener { void commandAction(Command c, Displayable d); }',
'lcdui.Form': '''public class Form extends Displayable {
    public Form(String title) {}
    public void addCommand(Command c) {}
    public int append(Item item) { return 0; }
    public void setCommandListener(CommandListener listener) {}
}''',
'lcdui.Item': 'public class Item {}',
'lcdui.TextField': '''public class TextField extends Item {
    String value;
    public TextField(String s,String text,int n,int flags) { value=text; }
    public String getString() { return value; }
}''',
'lcdui.Font': '''public class Font {
    static final java.awt.Font font=new java.awt.Font("Dialog",java.awt.Font.BOLD,10);
    public static Font getFont(int f,int s,int z) { return new Font(); }
    public int stringWidth(String s) { return Canvas.screen.ctx.getFontMetrics(font).stringWidth(s); }
}''',
'lcdui.Image': '''public class Image {
    java.awt.image.BufferedImage image;
    public static Image createImage(byte[] bytes,int offset,int length) {
        try {
            Image result=new Image();
            result.image=javax.imageio.ImageIO.read(new java.io.ByteArrayInputStream(bytes,offset,length));
            if(result.image==null) throw new AssertionError("ImageIO failed");
            return result;
        } catch(java.io.IOException e) { throw new AssertionError(e); }
    }
    public int getWidth() { return image.getWidth(); }
    public int getHeight() { return image.getHeight(); }
    public Graphics getGraphics() { return new Graphics(image); }
}''',
'lcdui.Graphics': '''public class Graphics implements com.nokia.mid.ui.DirectGraphics {
    public java.awt.image.BufferedImage image;
    java.awt.Graphics2D ctx;
    public Graphics(java.awt.image.BufferedImage img) {
        image=img; ctx=img.createGraphics(); ctx.setFont(Font.font);
        setClip(0,0,img.getWidth(),img.getHeight());
    }
    public void setClip(int x,int y,int w,int h) { ctx.setClip(x,y,w,h); }
    public void setColor(int color) { ctx.setColor(new java.awt.Color(color)); }
    public void setFont(Font f) { ctx.setFont(Font.font); }
    public void fillRect(int x,int y,int w,int h) { ctx.fillRect(x,y,w,h); }
    public void drawString(String s,int x,int y,int anchor) {
        if((anchor&1)!=0) x-=ctx.getFontMetrics().stringWidth(s)/2;
        ctx.drawString(s,x,y+ctx.getFontMetrics().getAscent());
    }
    public void drawImage(Image img,int x,int y,int anchor) {
        ctx.drawImage(img.image,x,y,null);
    }
    public void getPixels(short[] out,int start,int pitch,int x,int y,int w,int h,int fmt) {
        if(fmt!=4444) throw new AssertionError(fmt);
        for(int j=0;j<h;j++) for(int i=0;i<w;i++) {
            int p=image.getRGB(x+i,y+j);
            out[start+j*pitch+i]=(short)((p>>>16&0xf000)|(p>>>12&0xf00)|(p>>>8&0xf0)|(p>>>4&15));
        }
    }
    java.util.Map<short[],java.awt.image.BufferedImage> cache =
        new java.util.WeakHashMap<short[],java.awt.image.BufferedImage>();
    public void drawPixels(short[] data,boolean alpha,int start,int pitch,int x,int y,int w,int h,int transform,int fmt) {
        if(fmt!=4444 || (transform!=0 && transform!=8192) || start!=0 || pitch!=w)
            throw new AssertionError("unhandled pixel format");
        java.awt.image.BufferedImage img=cache.get(data);
        if(img==null) {
            img=new java.awt.image.BufferedImage(w,h,java.awt.image.BufferedImage.TYPE_INT_ARGB);
            for(int j=0;j<h;j++) for(int i=0;i<w;i++) {
                int p=data[j*w+i];
                img.setRGB(i,j,((p&0xf000)<<12|(p&0xf00)<<8|(p&0xf0)<<4|(p&15))*17);
            }
            cache.put(data,img);
        }
        if(transform==8192) ctx.drawImage(img,x+w,y,-w,h,null);
        else ctx.drawImage(img,x,y,null);
    }
}''',
'rms.RecordStore': '''public class RecordStore {
    public static RecordStore openRecordStore(String s,boolean create) { return new RecordStore(); }
    public void closeRecordStore() {}
    public int getNumRecords() { return 0; }
    public byte[] getRecord(int n) { throw new UnsupportedOperationException(); }
    public void setRecord(int n,byte[] data,int i,int len) {}
    public int addRecord(byte[] data,int i,int len) { return 1; }
}''',
'io.Connection':'public interface Connection { void close(); }',
'io.Connector':'''public class Connector {
    public static Connection open(String url) { throw new UnsupportedOperationException("Offline"); }
}''',
'io.HttpConnection':'''public interface HttpConnection extends Connection {
    int getResponseCode();
    void setRequestMethod(String method);
    void setRequestProperty(String key,String value);
    java.io.DataInputStream openDataInputStream();
    java.io.OutputStream openOutputStream();
}''',
'com.nokia.mid.ui.FullCanvas':'public abstract class FullCanvas extends javax.microedition.lcdui.Canvas {}',
'com.nokia.mid.ui.DeviceControl':'''public class DeviceControl {
    public static void setLights(int i,int j) {}
    public static void startVibra(int i,long t) {}
}''',
'com.nokia.mid.ui.DirectGraphics':'''public interface DirectGraphics {
    void drawPixels(short[] a,boolean alpha,int off,int pitch,int x,int y,int w,int h,int transform,int fmt);
    void getPixels(short[] a,int off,int pitch,int x,int y,int w,int h,int fmt);
}''',
'com.nokia.mid.ui.DirectUtils':'''public class DirectUtils {
    public static DirectGraphics getDirectGraphics(javax.microedition.lcdui.Graphics g) { return g; }
    public static javax.microedition.lcdui.Image createImage(byte[] b,int off,int len) {
        return javax.microedition.lcdui.Image.createImage(b,off,len);
    }
}''',
'com.nokia.mid.sound.Sound':'''public class Sound {
    public Sound(byte[] data,int format) {}
    public void play(int loop) {}
    public void stop() {}
    public int getState() { return 1; }
}''',
'media.Manager':'''public class Manager {
    public static Player createPlayer(java.io.InputStream stream,String type) { return null; }
}''',
'media.Player':'''public interface Player {
    void setLoopCount(int n); void realize(); void prefetch(); void start(); int getState(); void stop();
}'''
}


def sources(path):
    files = []
    for name, body in STUBS.items():
        if not name.startswith('com.'):
            name = 'javax.microedition.'+name
        package, cls = name.rsplit('.',1)
        f = path / (cls+'.java')
        f.write_text(f'package {package};\n{body}\n','utf8')
        files.append(f)
    return files
