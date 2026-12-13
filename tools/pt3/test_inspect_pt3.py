"""python -I tools/pt3/test_inspect_pt3.py [MmcM-directory]"""

import runpy
import sys
import unittest
from collections import Counter
from pathlib import Path
from struct import pack, pack_into


api = runpy.run_path(str(Path(__file__).with_name('inspect_pt3.py')))
validate, Player = api['validate'], api['Player']
collection = None


def module(a='d1 50', b='d0', c='d0', *, sample=((0, 143, 0),), ornament=(0,), version=6):
    """Small, independently constructed three-column fixture, one position."""
    data = bytearray(209)
    data[:14] = f'ProTracker 3.{version}'.encode()
    pack_into('<5BH', data, 98, 32, 2, 3, 1, 0, 203)
    data[202] = 255
    for i, stream in enumerate((a, b, c)):
        pack_into('<H', data, 203 + i * 2, len(data))
        data.extend(bytes.fromhex(stream) + b'\0')
    pack_into('<H', data, 107, len(data))
    data.extend((0, len(sample)))
    for line in sample:
        data.extend(pack('<BBh', *line))
    pack_into('<H', data, 169, len(data))
    data.extend((0, len(ornament)))
    data.extend(pack(f'{len(ornament)}b', *ornament))
    return bytes(data)


class DiagnosticTests(unittest.TestCase):
    def test_columns_and_postfix(self):
        song = validate(module('d1 01 08 09 b1 02 50 04 01 ff ff 02 03 00 c0',
                               'd1 52 d0 53 54', 'b1 04 d0'))
        rows = list(song.rows())
        self.assertEqual([r[2] for r in rows], [4] * 4)
        self.assertEqual(rows[0][3][0].effects, [(9, 4, 0), (8, 1, -1), (1, 2, 3)])
        self.assertEqual(rows[1][3][0], None)
        self.assertEqual(rows[2][3][0].note, -1)
        self.assertEqual(rows[3][3][1].note, 4)
        self.assertEqual(rows[3][3][2], None)
        self.assertEqual(api['analyse'](song)['ticks'], 16)

    def test_ornament_sample_and_envelope(self):
        # Signed envelope offset -1 and tone offset -2 are retained. The
        # second sample line adds noise instead and masks the envelope.
        song = validate(module('1c 00 20 02 08 50 01 02 00',
                               sample=((0xfe, 0xe0, -2), (0x83, 15, 0)), ornament=(-12, 12)))
        p = Player(song)
        p.begin_row(0, song.patterns[0][0])
        a = p.voices[0]
        p.tick()
        self.assertEqual((a.period, a.amplitude, p.env_period), (3342, 17, 31))
        self.assertEqual(p.buzz, 111)
        p.tick()
        self.assertEqual((a.period, a.amplitude, p.env_period, p.noise_period), (1670, 15, 34, 1))
        self.assertEqual(p.buzz, 0)
        p.tick()
        self.assertEqual((a.period, a.amplitude, p.env_period), (3340, 17, 34))

    def test_gliss_and_portamento(self):
        for version, after in ((5, 3344), (6, 3353)):
            song = validate(module('d1 01 50 01 03 00 02 51 01 00 00 64 00',
                                   'b1 02 d0', 'b1 02 c0', version=version))
            p = Player(song)
            a = p.voices[0]
            p.begin_row(0, song.patterns[0][0])
            for expected in (3344, 3347, 3350):
                p.tick()
                self.assertEqual(a.period, expected)
            p.begin_row(1, song.patterns[0][1])
            for expected in (after, after - 100, 3157):
                p.tick()
                self.assertEqual(a.period, expected)
            self.assertIsNone(a.target)

    def test_real_offsets_and_gate(self):
        raw = bytearray(module('d1 03 04 05 50 01 02 01 01 51', 'b1 02 d0', 'b1 02 d0',
                               sample=((0, 143, 0), (0, 142, 1)), ornament=(0, 1)))
        raw[99] = 3
        song = validate(bytes(raw))
        self.assertEqual((song.table, len(api['REAL'])), (3, 96))
        p = Player(song)
        v = p.voices[0]
        p.begin_row(0, song.patterns[0][0])
        for amplitude, cursor in ((14, 0), (0, 0), (0, 0), (15, 1)):
            p.tick()
            self.assertEqual((v.amplitude, v.sample_pos, v.orn_pos), (amplitude, cursor, cursor))
            if amplitude == 14:
                self.assertEqual(v.period, 0xc22 + 1)
        p.begin_row(1, song.patterns[0][1])
        self.assertEqual((v.active, v.gate_count, v.sample_pos, v.orn_pos), (True, 0, 0, 0))

    def test_offset_bounds_and_zero_delays(self):
        for version, period in ((6, 3344), (7, 3347)):
            song = validate(module('d1 03 04 05 50 08 00 02 0a 01 d0 00 03 00',
                                   'b1 02 d0', 'b1 02 d0', version=version))
            p = Player(song)
            v = p.voices[0]
            p.begin_row(0, song.patterns[0][0])
            self.assertEqual((v.sample_pos, v.orn_pos), (0, 0))
            p.begin_row(1, song.patterns[0][1])
            self.assertEqual(v.gate_count, 0)
            for _ in range(3):
                p.tick()
            self.assertEqual(v.period, period)
        for cmd in ('d1 03 50 40', 'd1 04 50 80', 'd1 05 50 00 02', 'd1 05 50 01', '06 d0'):
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                validate(module(cmd))

    def test_buzz_priority(self):
        hz = api['buzz_hz']
        self.assertEqual(hz(15, 12, 62), 0)
        self.assertEqual(hz(16, 12, 62), 55)
        self.assertEqual(hz(31, 14, 62), 27)
        self.assertEqual(hz(16, 10, 62), 27)
        self.assertEqual(hz(16, 1, 62), 0)
        self.assertEqual(hz(16, 8, 0), 3463)
        self.assertEqual(hz(16, 8, 174), 0)

    def test_reject_malformed(self):
        raw = module()
        for end in range(len(raw)):
            with self.assertRaises(ValueError):
                validate(raw[:end])
        for index, value in ((0, 0), (13, 52), (98, 1), (99, 4), (100, 0), (101, 0), (102, 1),
                             (103, 0), (201, 1), (202, 0), (203, 1), (206, 255), (107, 1),
                             (169, 1), (-9, 1), (-8, 65), (-3, 1), (-2, 0)):
            bad = bytearray(raw)
            bad[index] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                validate(bytes(bad))
        for command in ('50', 'd2 50', '41 d0', '10 03 50', '10 40 50', 'b1 00 d0',
                        'b1 81 d0', 'b1 02 d0', '09 d0 00', '05 d0 01 01', '01 d0 02',
                        '02 d0 01 00 00 01 00', '09 09 09 09 09 d0 01 01 01 01 01'):
            with self.subTest(command=command), self.assertRaises(ValueError):
                validate(module(command))

    def test_mmcm(self):
        if collection is None:
            self.skipTest('pass the MmcM directory to test local modules')
        files = api['corpus'](collection)
        self.assertEqual(Counter(f.parent.name for f in files), {'2017': 17, '2018': 4, '2019': 5, '2000': 1})
        totals = Counter()
        effects = Counter()
        for path in files:
            song = validate(path.read_bytes())
            stats = api['analyse'](song)
            effects.update(stats['effects'])
            totals.update({k: stats[k] for k in ('ticks', 'rows', 'buzz_ticks')})
            if '_Fret_' in path.name:
                self.assertEqual((stats['ticks'], stats['loop_tick']), (3072, 768))
                p = Player(song)
                for _, row, speed, cells in song.rows():
                    if row == 16:
                        break
                    p.begin_row(row, cells)
                    if row % 2 == 0:
                        self.assertEqual(p.voices[1].note, (57, 57, 57, 57, 50, 57, 57, 50)[row // 2])
                    if row % 4 == 0:
                        self.assertEqual(p.voices[0].note, (26, 38, 38, 38)[row // 4])
                    self.assertEqual(p.voices[2].active, row >= 8)
                    for tick in range(speed):
                        p.tick()
                        if not row and not tick:
                            self.assertEqual([(v.period, v.amplitude) for v in p.voices],
                                             [(745, 15), (41, 15), (0, 0)])
                        attack = row % 4 == tick == 0
                        self.assertEqual(p.buzz, 0 if attack else (37, 73, 0, 73)[row // 4])
            if 'desertv4' in path.name:
                p = Player(song)
                p.begin_row(0, song.patterns[song.positions[0]][0])
                p.tick()
                self.assertEqual(p.buzz, 0)
                p.tick()
                self.assertEqual((p.shape, p.env_period, p.buzz), (14, 62, 27))
        self.assertEqual(totals, {'rows': 52728, 'ticks': 177587, 'buzz_ticks': 92799})
        self.assertEqual(effects, {1: 312, 2: 209, 8: 153, 9: 3886})


if __name__ == '__main__':
    if len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
        collection = Path(sys.argv.pop(1))
    unittest.main()
