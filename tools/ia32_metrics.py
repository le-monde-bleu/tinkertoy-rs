"""Archive or replay v86 lifecycle ELF footprints and serial heap records."""

import hashlib, io, json, sys, zipfile
from pathlib import Path
from measure import ELFFile

root = Path("results/2026-12-18-ia32-dynamic")
archive = root / "images.zip"
build = Path("target/ia32")
names = ("lifecycle", "dynamic", "retained")
if "--write" in sys.argv:
    root.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(build / (name + ".elf"), name + ".elf")
    (root / "policies.json").write_bytes((build / "policies.json").read_bytes())
runs = json.loads((root / "policies.json").read_text())
footprints = {}
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name in names:
        raw = z.read(name + ".elf")
        elf = ELFFile(io.BytesIO(raw))
        assert elf.header["e_machine"] == "EM_386"
        seg = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        footprints[name] = dict(
            file_bytes=sum(s["p_filesz"] for s in seg),
            loaded_bytes=sum(s["p_memsz"] for s in seg),
            sha256=hashlib.sha256(raw).hexdigest(),
        )
        if name == "lifecycle":
            continue
        trial = runs[name]
        lines = trial["text"].splitlines()
        assert lines[:6] == ["start parent resume exit"] * 6 and lines[15:] == ["PASS"]
        assert len(trial["snapshots"]) == 9
        prev = (0, 0, 0)
        for i, row in enumerate(trial["snapshots"]):
            prefix = "DROP" if i == 8 else ("321 PIT" if i % 2 else "123 PIT")
            assert lines[i + 6] == prefix + " " + " ".join(map(str, row))
            live, peak, calls, frees, failed = row
            assert 0 <= live <= peak <= 1024 and peak > 0 and failed == 0
            assert calls >= frees > 0 and (live == 0) == (calls == frees)
            assert (live > 0) == (name == "retained" and i < 8)
            assert all(a >= b for a, b in zip((peak, calls, frees), prev))
            prev = (peak, calls, frees)
assert runs["dynamic"]["snapshots"][-1][2] > runs["retained"]["snapshots"][-1][2]
path = root / "sizes.json"
if "--write" in sys.argv:
    path.write_text(json.dumps(footprints, indent=2) + "\n")
assert footprints == json.loads(path.read_text())
print(footprints)
print("IA-32 image and policy records PASS")
