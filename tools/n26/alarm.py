"""ARM active stack and interrupt replay on the actual paired images."""

import gzip
from pathlib import Path as P

assert __debug__
s = P("target/n26run/trace.py").read_text()
s = (
    s[: s.index("inputs =")]
    + """
for mode in ["queue","close"]:
    for i in range(16):
        if i & 2:continue
        role="edge"
        side=mode+"-"+str(i)
        p=root/(mode+"-arm")/f"edge-{i}.json"
        record=json.loads(p.read_bytes())
        d=P("target")/("ack26-"+side)
        d.mkdir(exist_ok=True)
        out=root/"alarm"
        out.mkdir(exist_ok=True)
        raw=d/"original.elf"
        raw.write_bytes(gzip.decompress(p.with_suffix(".elf.gz").read_bytes()))
        assert record["sha256"]==sha(raw)
        inputs={sha(raw):raw}
"""
    + s[s.index("        print(side,") :]
)
s = s.replace(
    'frames = record["frames"]',
    'frames = record["frames"] + [dict(tx=t,rx=r) for t,r in record["delayed"]]',
)
exec(compile(s, "alarm", "exec"))
