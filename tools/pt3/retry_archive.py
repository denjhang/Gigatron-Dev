"""Try archive normalization on parser rejections, keeping raw ZXTune references."""
import json
import sys
from compare_regs import base, compare
sys.path.insert(0, 'scripts')
from pt3_complete import normalize

with (base/'normalized.jsonl').open('w') as out:
    for line in (base/'compare.jsonl').read_text().splitlines():
        k, _, _, _, status = json.loads(line)
        if status.startswith(('ValueError','IndexError')):
            try:
                data = normalize((base/(k+'.pt3')).read_bytes())
                row = compare(k, data)
            except (ValueError,IndexError) as exc:
                row = k, 0, {}, {}, repr(exc)
            print(json.dumps(row),file=out)
