"""From workspace root: python -B experiments/p22-delivery/measure.py NEW_DIRECTORY."""

from pathlib import Path as P
import hashlib, sys, subprocess as sp, json, tempfile, shutil

sys.path[:0] = ["experiments/phase1", "../tinkertoy-rs-open/.emu"]
import run as r
from elftools.elf.elffile import ELFFile

if not __debug__ or len(sys.argv) != 2:
    raise SystemExit(__doc__)
dest = P(sys.argv[1]).resolve()
dest.mkdir(parents=True)
base = "0c15ba3a5de5c8d46980bc30d16a63161f6914ab"
arch = "thumbv7m-none-eabi"
names = ["cpp", "word", "batch", "newword", "copy", "view"]
changed = [
    "apps/gateway/src/lib.rs",
    "modules/src/services/pool.rs",
    "systems/gateway/src/main.rs",
    "systems/gateway/Cargo.toml",
]


def stage(w):
    sp.run(
        [sys.executable, "-B", "experiments/p22-eval/build.py", w, "stage"],
        check=True,
        env=r.env,
    )
    snap = r.read(w / "out/inputs.json")
    sp.run(
        [
            "git",
            "diff",
            "--quiet",
            snap["pin"],
            base,
            "--",
            "foundation",
            "systems",
            "modules",
            "apps",
            "composition",
            "Cargo.toml",
            "Cargo.lock",
        ],
        check=True,
    )
    sp.run(["git", "diff", "--quiet", base, "--", "foundation"], check=True)
    hashes = {
        f: hashlib.sha256(P(f).read_text(encoding="utf8").encode()).hexdigest()
        for f in changed
    }
    snap.update(branch_base=base, changed=hashes)
    r.write(dest / "inputs.json", snap)


def build(w):
    p = w / "experiments/p9/check.mjs"
    original = p.read_text()
    records = []
    for name in names[1:]:
        if name == "newword":
            for f in changed:
                shutil.copyfile(f, w / f)
        assert original.count('"boot,batch"') == 1
        p.write_text(
            original.replace('"boot,batch"', '"boot,batch-copy"')
            if name == "copy"
            else original
        )
        selected = "arm,p9,gateway" + (
            ",cpp" if name == "word" else ",pc" if name in ("newword", "view", "copy") else ""
        )
        rows = json.loads(
            sp.check_output(
                ["node", "experiments/p9/check.mjs", r.deps],
                cwd=w,
                env=dict(
                    r.env, GATEWAY_BATCH=str(int(name not in ("word", "newword"))), P9_ONLY=selected
                ),
            )
        )["results"]
        for row in rows:
            label = name if row["variant"] == "p9" else "cpp"
            if label == "cpp":
                image = (
                    w / "results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf"
                )
                assert (
                    r.sha(image)
                    == r.read(P("experiments/p22-eval/results/guest.json"))["elf"][
                        "cpp"
                    ]
                )
            else:
                image = w / "target" / row["target"] / "release/gateway"
            assert row["sha256"] == r.sha(image)
            if records:
                assert all(records[0][k] == row[k] for k in ("tx", "rx", "fragments"))
            if row["target"] == arch:
                shutil.copyfile(image, w / (label + ".elf"))
            records.append(dict(row, variant=label))
    assert len(records) == 9 and {
        row["variant"] for row in records if row["target"] == arch
    } == set(names)
    for target in (dest, w / "out"):
        r.write(target / "p9.json", dict(results=records))


def script(w, name, src, *args):
    path = w / (name + ".py")
    path.write_text(src, encoding="utf8")
    sp.run([sys.executable, "-B", path, w, *args], check=True, env=r.env)


def trace(w):
    s = P("experiments/p10/trace.py").read_text().replace("lm3s811evb", "lm3s6965evb")
    s = (
        s[: s.index("    image = (")]
        + '    image=root/"results/2026-12-18-acceptance/accept-apps/cpp-uart-gateway.elf" if v=="cpp" else root/(v+".elf")\n'
        + s[s.index("    assert sha(image)") :]
    )
    for i in range(3):
        part = dest if not i else dest / f"trial{i+1}"
        part.mkdir(exist_ok=True)
        script(w, "trace", s)
        for f in (w / "out").glob("*-gateway.*"):
            shutil.move(f, part / f.name)


def layout(w):
    data = {}
    for label in names + ["original"]:
        img = (
            w / (label + ".elf")
            if label != "original"
            else w / "results/2026-12-18/cpp-gateway.elf"
        )
        stacks = {}
        if label != "original":
            meta = r.read(dest / (label + "-gateway.json"))["meta"]
            assert meta["sha256"] == r.sha(img)
            stacks = meta["stacks"]
        with img.open("rb") as f:
            elf = ELFFile(f)
            sections = [
                [s.name, s["sh_addr"], s["sh_size"], s["sh_type"]]
                for s in elf.iter_sections()
                if s["sh_flags"] & 2 and s["sh_size"]
            ]
            if label not in ("cpp", "original"):
                syms = [
                    s.name for s in elf.get_section_by_name(".symtab").iter_symbols()
                ]
                assert not any(
                    "__rust_alloc" in n or n in ("malloc", "free") for n in syms
                )
                assert any("4POOL" in n for n in syms) == (label not in ("word", "newword"))
        flash = ram = 0
        for name, a, n, t in sections:
            if t != "SHT_NOBITS":
                flash += n
            if 0x20000000 <= a < 0x20010000 and name != ".stacks":
                ram += n - sum(
                    max(0, min(a + n, b + l) - max(a, b)) for b, l in stacks.values()
                )
        budget = (
            ram + sum(l for b, l in stacks.values()) + 16 * (len(stacks) - 1)
            if stacks
            else None
        )
        data[label] = dict(
            sha256=r.sha(img), flash=flash, static=ram, budget=budget, sections=sections
        )
        print(label, flash, ram, budget, flush=True)
    r.write(dest / "layout.json", data)


def perf(w):
    s = (
        P("experiments/phase1/perf.py")
        .read_text()
        .replace("lm3s811evb", "lm3s6965evb")
        .replace(
            "from run import",
            'import sys\nsys.path.insert(0,"experiments/phase1")\nfrom run import',
        )
    )
    s = (
        s[: s.index("images = dict(")]
        + 'images={k:w/(k+".elf") for k in '
        + repr(names)
        + "}\n"
        + s[s.index("sp.run(") :]
    )
    mark = (
        '        for label in ["cpp", "rust"] if block % 2 == 0 else ["rust", "cpp"]:'
    )
    assert s.count(mark) == 1
    s = s.replace(
        mark,
        """        order=list(images)
        j=(block//2)%len(order)
        order=order[j:]+order[:j]
        for label in order if block%2==0 else order[::-1]:""",
    )
    script(w, "perf", s, "rtt", "guest")
    for k in ("rtt", "guest"):
        shutil.copyfile(w / "out" / (k + ".json"), dest / (k + ".json"))


with tempfile.TemporaryDirectory(dir=P.home(), prefix="tt-view-") as tmp:
    w = P(tmp)
    stage(w)
    build(w)
    trace(w)
    layout(w)
    perf(w)
