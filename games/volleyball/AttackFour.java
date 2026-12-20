// Generate local Z80 analysis from a verified MSX cartridge image.
//@category MSX

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.io.PrintWriter;
import java.nio.file.Path;

public class AttackFour extends GhidraScript {
    private void bios(int offset, String name) throws Exception {
        Address entry = toAddr(offset);
        currentProgram.getFunctionManager().createFunction("BIOS_" + name, entry,
            new AddressSet(entry), SourceType.USER_DEFINED);
    }

    private void nameRoutine(int offset, String name) throws Exception {
        Function f = getFunctionAt(toAddr(offset));
        if (f == null) throw new IllegalStateException("Missing function " + name);
        f.setName(name, SourceType.USER_DEFINED);
    }

    private void annotate() throws Exception {
        nameRoutine(0x41a3, "mirror_cart_slot");
        nameRoutine(0x45fd, "copy_or_recolor_team_tiles");
        nameRoutine(0x4915, "prepare_serve");
        nameRoutine(0x4d63, "reset_formation");
        nameRoutine(0x522e, "poll_hit_window");
        nameRoutine(0x5264, "adjust_hit_keys_or_stick1");
        nameRoutine(0x52e5, "adjust_hit_stick2");
        nameRoutine(0x545f, "advance_ball_and_poll_hits");
        nameRoutine(0x5da0, "classify_court_half");
        nameRoutine(0x5ed1, "advance_ball");
        nameRoutine(0x5f8b, "switch_vertical_phase");
        nameRoutine(0x5fc7, "deactivate_ball");
        nameRoutine(0x600d, "load_launch_position");
        nameRoutine(0x601a, "draw_ball_layers");
        nameRoutine(0x607d, "advance_depth_divider");
        nameRoutine(0x608a, "finish_ball_and_shadow");
        nameRoutine(0x60e6, "load_match_graphics");
        nameRoutine(0x67b6, "tile_offset_to_xy");
        nameRoutine(0x69d0, "idle_first_four");
        nameRoutine(0x6a19, "idle_second_four");
        nameRoutine(0x6b27, "init_formation_offsets");
        nameRoutine(0x6b70, "erase_player_tiles");
        nameRoutine(0x6e6f, "load_pose_pairs_00_14");
        nameRoutine(0x6eb5, "load_pose_pairs_20_34");
        nameRoutine(0x6efb, "load_pose_pairs_40_54");
        nameRoutine(0x6f87, "replace_pose_pair_60");
        nameRoutine(0x6ff0, "replace_pose_pair_74");
        nameRoutine(0x7086, "copy_four_sprite_patterns");
        nameRoutine(0x722b, "draw_two_by_three_tiles");
        nameRoutine(0x8032, "update_rally");
        nameRoutine(0x87e1, "point_side1");
        nameRoutine(0x87fb, "point_side2");
        nameRoutine(0x8815, "resolve_point_or_sideout");
        nameRoutine(0x8882, "check_two_point_lead");
        nameRoutine(0x8cb2, "main_loop");
        nameRoutine(0x8ce1, "menu_two_choices");
        nameRoutine(0x8e68, "demo_until_trigger");
        nameRoutine(0x8eb4, "match_iteration");
        nameRoutine(0x9be0, "opening");
        nameRoutine(0xb000, "init_vdp_and_copy_tables");
    }

    private void seed(int offset, String name) throws Exception {
        Address a = toAddr(offset);
        addEntryPoint(a);
        disassemble(a);
        Function f = getFunctionAt(a);
        if (f == null) f = createFunction(a, name);
        if (f == null) throw new IllegalStateException("Cannot label " + a);
        f.setName(name, SourceType.USER_DEFINED);
    }

    @Override public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args[0].equals("init")) {
            if (getShort(toAddr(0x4000)) != 0x4241 || getShort(toAddr(0x4002)) != 0x4010)
                throw new IllegalArgumentException("Unexpected MSX header or mapping");
            currentProgram.getMemory().createUninitializedBlock("RAM", toAddr(0xc000), 0x4000, false);
            currentProgram.getMemory().createUninitializedBlock("BIOS", toAddr(0), 0x4000, false);
            bios(0x41, "DISSCR"); bios(0x44, "ENASCR"); bios(0x47, "WRTVDP");
            bios(0x4a, "RDVRM"); bios(0x4d, "WRTVRM"); bios(0x53, "SETWRT");
            bios(0x56, "FILVRM"); bios(0x5c, "LDIRVM"); bios(0x62, "CHGCLR");
            bios(0x93, "WRTPSG"); bios(0xd5, "GTSTCK"); bios(0xd8, "GTTRIG");
            bios(0x138, "RSLREG"); bios(0x13b, "WSLREG"); bios(0x141, "SNSMAT");
            createLabel(toAddr(0xee4f), "scene", true);
            createLabel(toAddr(0xee11), "player_state_1", true);
            createLabel(toAddr(0xee21), "tile_offset_1", true);
            createLabel(toAddr(0xee39), "patterns_60", true);
            createLabel(toAddr(0xee3b), "patterns_74", true);
            createLabel(toAddr(0xee3d), "colors_60", true);
            createLabel(toAddr(0xee3f), "colors_74", true);
            createLabel(toAddr(0x76b0), "sat_patterns", true);
            createLabel(toAddr(0xee50), "serving_side", true);
            createLabel(toAddr(0xee7a), "ball_active", true);
            createLabel(toAddr(0xee7b), "ball_xy", true);
            createLabel(toAddr(0xee7d), "ball_height", true);
            createLabel(toAddr(0xee85), "vertical_phase", true);
            createLabel(toAddr(0xee88), "phase_age", true);
            createLabel(toAddr(0xee89), "flight_direction", true);
            createLabel(toAddr(0xee8a), "x_step", true);
            createLabel(toAddr(0xee8b), "rise_step", true);
            createLabel(toAddr(0xee8c), "gravity_step", true);
            createLabel(toAddr(0xee8d), "depth_step", true);
            createLabel(toAddr(0xeeae), "points_1", true);
            createLabel(toAddr(0xeeaf), "points_2", true);
            seed(0x4010, "cart_start");
            return;
        }
        Path dir = Path.of(args[1]);
        annotate();
        Listing listing = currentProgram.getListing();
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        try (PrintWriter asm = new PrintWriter(dir.resolve("attack4.lst").toFile(), "UTF-8");
             PrintWriter code = new PrintWriter(dir.resolve("attack4.c").toFile(), "UTF-8");
             PrintWriter index = new PrintWriter(dir.resolve("functions.tsv").toFile(), "UTF-8")) {
            for (Instruction ins : listing.getInstructions(true)) {
                Address addr = ins.getAddress();
                Function f = getFunctionAt(addr);
                if (f != null) asm.println("\n; " + f.getName());
                asm.printf("%s  %s%n", addr, ins);
            }
            index.println("address\tname\tbody_bytes\tdecompiled");
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                if (f.getEntryPoint().getOffset() < 0x4000) continue;
                monitor.checkCancelled();
                var res = decomp.decompileFunction(f, 15, monitor);
                index.printf("%s\t%s\t%d\t%b%n", f.getEntryPoint(), f.getName(),
                             f.getBody().getNumAddresses(), res.decompileCompleted());
                code.println("\n/* " + f.getEntryPoint() + " */");
                code.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() :
                             "/* " + res.getErrorMessage() + " */");
            }
        } finally {
            decomp.dispose();
        }
    }
}
