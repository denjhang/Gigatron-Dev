// Execute selected routines in the supplied ROM, without a machine BIOS.
//@category MSX
import ghidra.app.emulator.EmulatorHelper;
import ghidra.app.script.GhidraScript;
import java.io.PrintWriter;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

public class ProbeAttackFour extends GhidraScript {
    private EmulatorHelper cpu;
    private final Map<Integer, Integer> writes = new LinkedHashMap<>();

    private int read(int address) {
        return cpu.readMemoryByte(toAddr(address)) & 255;
    }

    private void put(int address, int... values) {
        byte[] bytes = new byte[values.length];
        for (int i = 0; i < values.length; i++) bytes[i] = (byte)values[i];
        cpu.writeMemory(toAddr(address), bytes);
    }

    private void call(int entry) throws Exception {
        writes.clear();
        put(0xf300, 0xff, 0xff);
        cpu.writeRegister("SP", 0xf300);
        cpu.writeRegister(cpu.getPCRegister(), entry);
        for (int step = 0; step < 2500; step++) {
            int pc = (int)cpu.getExecutionAddress().getOffset();
            if (pc == 0xffff) return;
            if (pc == 0x004d) {
                writes.put(cpu.readRegister("HL").intValue(), cpu.readRegister("A").intValue());
            } else if (pc != 0x005c && (pc < 0x4000 || pc >= 0xc000)) {
                throw new IllegalStateException("Unhandled call at " + cpu.getExecutionAddress());
            }
            if (!cpu.step(monitor)) throw new IllegalStateException(cpu.getLastError());
        }
        throw new IllegalStateException("Instruction budget exhausted at " + cpu.getExecutionAddress());
    }

    private void trajectory(PrintWriter log, int direction) throws Exception {
        put(0xee32, 0);
        put(0xee7a, 1);
        put(0xee7f, 128, 100, 6);
        put(0xee85, 0);
        put(0xee88, 0, direction, 4, 3, 1, 2);
        put(0xee9b, 0);
        for (int tick = 0; tick < 12; tick++) {
            call(0x5ed1);
            log.printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n", direction, tick,
                read(0xee7b), read(0xee7c), read(0xee7d), read(0xee85), read(0xee88),
                read(0xee9b), writes.get(0x1b04), writes.get(0x1b08), writes.get(0x1b0c));
            if (read(0xee9b) != 0) return;
        }
        throw new IllegalStateException("No landing");
    }

    private void score(PrintWriter results, int server, int outcome, int left, int right,
                       int sets1, int sets2) throws Exception {
        put(0xee00, new int[256]);
        put(0xee4f, 2, server);
        put(0xee59, sets1, sets2);
        put(0xee94, outcome);
        put(0xeea1, 2);
        put(0xeeaa, left / 10, left % 10, right / 10, right % 10, left, right);
        call(0x8815);
        results.printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
            server, outcome, left, right, sets1, sets2, read(0xee50), read(0xeeae),
            read(0xeeaf), read(0xee59), read(0xee5a), read(0xee8e), read(0xee8f));
    }

    @Override public void run() throws Exception {
        cpu = new EmulatorHelper(currentProgram);
        Path dir = Path.of(getScriptArgs()[0]);
        try (PrintWriter log = new PrintWriter(dir.resolve("trace.csv").toFile(), "UTF-8");
             PrintWriter results = new PrintWriter(dir.resolve("score.csv").toFile(), "UTF-8")) {
            cpu.writeRegister("F", 0);
            put(0x004d, 0xc9); // WRTVRM hook returns without changing registers.
            put(0x005c, 0xc9); // Ignore LDIRVM marker copies on a side-out.
            put(0xee00, new int[256]);
            log.println("direction,tick,x,y,z,phase,age,landed,layer1_y,layer2_y,shadow_y");
            trajectory(log, 1);
            trajectory(log, 2);
            results.println("server,outcome,a,b,sets_a,sets_b,next,points_a,points_b,wins_a,wins_b,winner,state");
            score(results, 1, 1, 5, 4, 0, 0);
            score(results, 2, 4, 5, 4, 0, 0);
            score(results, 1, 2, 14, 14, 0, 0);
            score(results, 2, 3, 13, 14, 0, 0);
            score(results, 1, 4, 15, 14, 2, 1);
            score(results, 2, 1, 14, 15, 1, 2);
        } finally {
            cpu.dispose();
        }
    }
}
