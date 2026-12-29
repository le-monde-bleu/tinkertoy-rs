"""Run after building all probe smoke bins and boot irrigation bins, both targets."""
from pathlib import Path
import re, struct, json, hashlib, subprocess

def source(paths):
    files = [p for path in paths for p in Path(path).rglob("*.rs") if "tests" not in p.parts]
    lines = [line.split("//")[0].strip() for p in files for line in
             p.read_text(encoding="utf8").split("#[cfg(test)]")[0].splitlines()]
    s = "\n".join(lines)
    return dict(files=len(files), sloc=sum(bool(l) for l in lines),
                branches=len(re.findall(r"\b(?:if|match|while|loop)\b|\bfor [^{};\n]+? in |=>|&&|\|\|", s)),
                traits=len(re.findall(r"\bpub trait\b",s)), unsafe=len(re.findall(r"\bunsafe\b",s)))

def elf(path):
    b = path.read_bytes()
    assert b[:6] == b"\x7fELF\x01\x01"
    start, = struct.unpack_from("<I",b,32)
    size,n = struct.unpack_from("<HH",b,46)
    rom = ram = 0
    for i in range(n):
        _,kind,flags,_,_,length = struct.unpack_from("<6I",b,start+i*size)
        if flags & 2:
            if kind != 8:
                rom += length
            if flags & 1:
                ram += length
    return dict(image=rom, writable=ram, sha256=hashlib.sha256(b).hexdigest())

print(json.dumps(dict(rustc=subprocess.check_output(["rustc","-V"],text=True).strip(),
    foundation=source(["foundation"]), framework=source(["foundation","modules","composition"]),
    systems=source(["systems/smoke/src","systems/irrigation/src"]),
    images={t+"/"+name:elf(Path("target",t,"release",name))
            for t in ("thumbv7m-none-eabi","i686-unknown-linux-gnu")
            for name in "p2 p7 clock threads events monitor actuator gateway".split()}),indent=2))
