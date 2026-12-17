"""Compare isolated PT3 builds on a directory of single-song PT3 inputs."""
import argparse, concurrent.futures, hashlib, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import catalog as c


def change(src, before, after):
    if src.count(before) != 1:
        raise ValueError(before)
    return src.replace(before, after)


def patch(work, variant):
    video, audio = work/'video.s', work/'pt3.s'
    v, a = video.read_text(), audio.read_text()
    wt, lane = 80, 109
    for opt in variant.split('+'):
        if opt == 'base':
            continue
        if opt.startswith('wt'):
            wt = int(opt[2:])
        elif opt.startswith('lane'):
            lane = int(opt[4:])
        elif opt == 'finish':
            v = change(v, 'MOVQB(2,R22+1);LDW(R9)', 'MOVQB(3,R22+1);LDW(R9)')
        elif opt == 'short':
            v = change(v, "SUBI(22);BGT('.stop')", "SUBI(30);BGT('.stop')")
        elif opt == 'pitch':
            for n in (48,24,12):
                v = change(v, f'LDW(R13);SUBI({n});STW(R13)', f'ADDSV(-{n},R13)')
            v = change(v,'LDW(R13);ADDI(96);STW(R13)','ADDSV(96,R13)')
        elif opt == 'pending':
            v = change(v, "LDWI('wt_left');PEEK();BNE('.stop')", "LDWI('wt_left');PEEK();BEQ('.idle');XORI(72);BNE('.stop');label('.idle')")
        elif opt == 'zeros':
            v = change(v, """label('.zeros')
        for i in range(8):""","""LSLW(2);ST(R15)
        label('.zeros')
        for i in range(2):""")
        elif opt == 'linear':
            v = change(v, """MOVQB(8,R15)
        label('.linear')
        PEEKV(R12);POKE(R11);ADDSV(1,R12);ADDSV(4,R11);DBNE(R15,'.linear')""", """MOVQB(2,R15)
        label('.linear')
        for i in range(4):
            PEEKV(R12);POKE(R11);ADDSV(1,R12);ADDSV(4,R11)
        DBNE(R15,'.linear')""")
        elif opt == 'stride':
            v = change(v, """MOVQB(4,R15)
        label('.copy')
        for i in range(2):""","""MOVQB(2,R15)
        label('.copy')
        for i in range(4):""")
        elif opt == 'direct':
            begin = a.index('STW(R14);SUBI(32);_BLE')
            end = a.index("        label('.voices')",begin)
            block = a[begin:end]
            a = change(a,block,block.replace('        MOVW(R14,R20)\n','').replace('R14','R20'))
        elif opt == 'reuse':
            v = change(v,"MOVW(R16,R19);_BRA('.row_mask')","MOVW(R16,R19);MOVQW(0,R12);_BRA('.row_mask')")
            v = change(v,"LD(R12+1);_BNE('.old_div')","LDW(R12);_BEQ('.next_digit');LD(R12+1);_BNE('.old_div')")
        elif opt == 'spare':
            v = change(v,"ADDI(184);SUBW(R9);BGT('.no')","ADDI(205);SUBW(R9);BGT('.no')")
        elif opt == 'gain':
            a = change(a, """LD(R13+1);STW(R14);LDWI(0x027f);SUBW(R14);DOKE(R10)
        LDW(R14);_BEQ('.key')""","""LD(R13+1);XORI(127);ADDWI(512);DOKE(R10)
        LD(R13+1);_BEQ('.key')""")
        elif opt == 'silent':
            a = change(a, """LDWI('env_noise');PEEK();_BEQ('.no_env_noise');MULW(R14)
        label('.no_env_noise');STW(R14)
        LDWI('noise_gain');PEEK();ADDW(R14);STW(R14);SUBI(32);_BLE('.noise_ready')""","""LDWI('env_noise');PEEK();_BEQ('.no_env_noise');MULW(R14)
        STW(R14);LDWI('noise_gain');PEEK();ADDW(R14);_BRA('.sum_gain')
        label('.no_env_noise')
        LDWI('noise_gain');PEEK()
        label('.sum_gain')
        STW(R14);SUBI(32);_BLE('.noise_ready')""")
        elif opt == 'quiet':
            a = change(a, """LDWI('pair_dirty');PEEK();_BEQ('.load')
        LDWI('pair_lanes');DEEK();_BNE('.load')
        LDW(R8);_BEQ('.load')""","""LDW(R8);_BEQ('.load')
        LDWI('pair_dirty');PEEK();_BEQ('.load')
        LDWI('pair_lanes');DEEK();_BNE('.load')""")
        elif opt == 'panel':
            p = work/'player.c'
            p.write_text(change(p.read_text(),'panel_age >= 4','panel_age >= 6'),newline='\n')
        elif opt == 'snapshot':
            v = change(v,"LDWI('live');ADDI(3);PEEK();STW(R11)", "LDWI(v('live')+3);PEEK();STW(R11)")
            v = change(v,"LDWI('draw_regs');ADDI(9);PEEK();ANDI(2)", "LDWI(v('draw_regs')+9);PEEK();ANDI(2)")
        elif opt == 'address':
            a = a.replace("LDWI('buzz_word');ADDI(1);PEEK()", "LDWI(v('buzz_word')+1);PEEK()")
        elif opt == 'lookup':
            a = change(a,"LDW(R16);ADDWI(-512);ADDWI('step_lo')","LDW(R16);ADDWI(v('step_lo')-512)")
        elif opt == 'dispatch':
            a = change(a, "PEEK();SUBI(1);BEQ('.packed_gate')", "PEEK();STW(R13);SUBI(1);BEQ('.packed_gate')")
            a = change(a,"        ADDI(3)\n        # A bass", "        # A bass")
            a = change(a, "        ADDI(1);STW(R13)\n        # First open", "        LDW(R13)\n        # First open")
        else:
            raise ValueError(opt)
    for x,y in [(80,wt),(109,lane),(29,lane-wt),(27,136-lane)]:
        if x != y:
            target = {80:"BRA('.deadline')",109:"BRA('.deadline')",29:'STW(R9)',27:'STW(R9)'}[x]
            v = change(v,f'SUBI({x});'+target, f'SUBI({y});'+target)
    video.write_text(v,newline='\n')
    audio.write_text(a,newline='\n')


def summarize(rows):
    visuals = [r['visual'] for r in rows]
    return dict(
        ticks=sum(r['count'] for r in rows),
        late=sum(r['late'] for r in rows),
        paints=sum(v['keyCommits']['immediate'] + v['keyCommits']['deferred']
                   if 'keyCommits' in v else v['stageCalls'][1] for v in visuals),
        paintMaxMs=max((v['keyCommits']['lagMs'] if 'keyCommits' in v else v['paintLagMs'])['max']
                       for v in visuals),
        visitMaxMs=max(g['max'] for v in visuals for g in v['visitGaps']),
        missedPeriods=sum(v['rawMissed'] for v in visuals),
        missedNoise=sum(v['noiseMiss'] for v in visuals),
        falseNoise=sum(v['noiseFalse'] for v in visuals),
        wtTicks=sum(r['tableTicks'] for r in rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('variants', nargs='+', help='base first, then e.g. pending+silent')
    parser.add_argument('--frames', type=int, default=603)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--only', nargs='+', type=int, help='Zero-based indices in filename order')
    parser.add_argument('--mode', choices=['1', '2', '3'])
    parser.add_argument('--revision', help='Local git revision for the C and assembly inputs')
    args = parser.parse_args()
    if args.frames <= 0 or args.workers <= 0:
        parser.error('frames and workers must be positive')
    sources = sorted(args.inputs.glob('*.pt3'), key=lambda p: p.name.lower())
    if not sources:
        parser.error('inputs must contain PT3 files')
    if args.only and any(i < 0 or i >= len(sources) for i in args.only):
        parser.error('song index out of range')
    tasks = [(f's{i}', p) for i, p in enumerate(sources) if not args.only or i in args.only]
    c.CACHE.mkdir(parents=True, exist_ok=True)
    for variant in args.variants:
        if not all(x.isalnum() for x in variant.split('+')):
            parser.error('expected variant names joined by +')
    orig = c.DEMO
    frozen = {}
    if args.revision:
        for src in ('player.c', 'display.c', 'voice.h', 'pt3.s', 'video.s'):
            frozen[src] = subprocess.check_output(
                ['git', 'show', '--end-of-options', f'{args.revision}:examples/pt3-player/{src}'],
                cwd=ROOT)

    def replay(task):
        name, path = task
        c.compile_volume(name, [path])
        f = c.build.BUILD / name
        cmd = ['node', ROOT/'tests/pt3-replay.mjs', '--gt1', f.with_suffix('.gt1'),
               '--frames', str(args.frames), '--visual', '--summary', '--live', f.with_suffix('.bin')]
        if args.mode:
            cmd += ['--mode', args.mode]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, check=True)
        row = json.loads(result.stdout.splitlines()[-1])
        row['liveHash'] = hashlib.sha256(f.with_suffix('.bin').read_bytes()).hexdigest()
        row['track'] = path.name
        f.with_suffix('.json').write_text(json.dumps(row))
        return row

    failures, reference = [], None
    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        for variant in args.variants:
            out = args.output.resolve()/variant
            # catalog uses process-global paths. Drain the pool before switching builds.
            c.build.BUILD = out
            c.DEMO = out/'src'
            shutil.copytree(orig, c.DEMO, dirs_exist_ok=True)
            for name, data in frozen.items():
                (c.DEMO/name).write_bytes(data)
            try:
                patch(c.DEMO, variant)
                futures = [pool.submit(replay, task) for task in tasks]
                concurrent.futures.wait(futures)
                rows = [f.result() for f in futures]
            except (ValueError, SystemExit, subprocess.CalledProcessError) as exc:
                failures.append(variant)
                print('FAILED', variant, exc, flush=True)
                continue
            if variant == 'base':
                reference = rows
            stats = summarize(rows)
            if reference:
                stats['liveChanged'] = [r['track'] for r, b in zip(rows, reference)
                                        if r['liveHash'] != b['liveHash']]
            print('RESULT', variant, json.dumps(stats), flush=True)
            (out/'summary.json').write_text(json.dumps(stats, indent=2))
    if failures:
        raise SystemExit('Failed variants: ' + ', '.join(failures))


if __name__ == '__main__':
    main()
