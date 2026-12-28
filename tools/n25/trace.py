"""Use the original ARM tracker on the matched Channel and Inline matrix images."""

from pathlib import Path as P

assert __debug__
s = P("target/n25run/trace.py").read_text()
s = (
    s[: s.index("inputs =")]
    + """
for role in ["pipeline"]:
    for side in ["arm","inline-arm"]:
        record = json.loads((root/side/"pipeline-31.json").read_bytes())
        assert record["key"]=="pipeline-arm/0"
        image=P("target")/("final25-arm" if side=="arm" else "light25-arm")/"pipeline-31.elf"
        assert record["sha256"]==sha(image)
        inputs={sha(image): image}
        d=P("target")/("matched25-"+side)
        d.mkdir(exist_ok=True)
        out=root/"matched"
        out.mkdir(exist_ok=True)
"""
    + s[s.index("        print(side,") :]
)
exec(compile(s, "matched", "exec"))
