"""Dedicated scratch probes. No production code generation."""

import sys, json, subprocess as sp, gzip
from pathlib import Path as P

assert __debug__
a = sys.argv[1]
assert a in ("arm", "ia32")
d = P("target/n25run")
root = P("results/open-assembly/n25")
# Run the original marker pass on the same instrumented units, new outputs only.
s = (d / "markers.py").read_text()
s = s.replace('"marks25-"', '"stage25-"').replace(
    '"results/open-assembly/n25/markers"', '"results/open-assembly/n25/stage"'
)
s = (
    s[: s.index("cases = [")]
    + """cases=[("pipeline","inline-stage"),("pipeline","inline-stage,"+choices["pipeline"])]
"""
    + s[s.index("for r, flags in cases:") :]
)
s = s.replace('if flags else ""', 'if "," in flags else ""')
exec(compile(s, "stage", "exec"), {"__name__": "__main__"})
assert (root / "stage" / a / "sites.json").read_bytes() == (
    root / "markers" / a / "sites.json"
).read_bytes()

# Reuse the boot oracle. Block folding of the sample pair in both recipes.
s = (d / "apps.py").read_text()
s = (
    s[: s.index("rows = csv.DictReader")]
    + """
rows = [dict(arch=a,role="pipeline",case=k,key="pipeline-"+a+"/0",result="plan")
        for k in ["channel","inline"]]
app=src/"apps/pipeline/src/lib.rs"
orig=app.read_bytes()
assert orig.count(b"in [17, 25]")==1
app.write_bytes(orig.replace(b"in [17, 25]", b"in core::hint::black_box([17, 25])"))
"""
    + s[s.index("for row in rows:") :]
)
s = s.replace('("recipes-" if extra', '("opaque-" if extra or not smoke').replace(
    '"final25-"', '"blind25-"'
)
s = s.replace(
    "flags = select(r, k)", 'flags = ["inline-stage"] if row["case"]=="inline" else []'
)
s = s.replace(
    'rec["no_heap"] = True',
    """rec["no_heap"] = True
        out.with_suffix(".elf.gz").write_bytes(gzip.compress(image.read_bytes(),mtime=0))""",
)
exec(
    compile(s + "\napp.write_bytes(orig)\n", "opaque", "exec"),
    {"__name__": "__main__", "gzip": gzip},
)
