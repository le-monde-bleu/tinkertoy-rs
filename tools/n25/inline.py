"""Run the same Pipeline matrix through the N25 application oracle."""

from pathlib import Path as P
import sys, gzip

assert __debug__ and sys.argv[1] in ("arm", "ia32")
d = P("target/n25run")
assert len(sys.argv) == 2
sys.argv.append("pipeline")
s = (d / "apps.py").read_text()
s = s.replace('("recipes-" if extra', '("inline-" if extra or not smoke')
s = s.replace('"final25-"', '"light25-"').replace(
    "flags = select(r, k)", 'flags = select(r, k) + ["inline-stage"]'
)
s = s.replace(
    'rec["no_heap"] = True',
    """rec["no_heap"] = True
        (dest / (out.stem+".elf.gz")).write_bytes(gzip.compress(image.read_bytes(),mtime=0))""",
)
assert '"inline-"' in s and '"light25-"' in s
exec(compile(s, str(d / "apps.py"), "exec"))
