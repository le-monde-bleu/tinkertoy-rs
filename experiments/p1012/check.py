"""Measure the fixed-size event send against the P10.11 UART and SP baseline."""

import sys, shutil, subprocess as sp, json, gzip, tempfile
from pathlib import Path as P

sys.path[:0] = ["experiments/phase1", "tools", "tools/n21", "../tinkertoy-rs-open/.emu"]
from run import prepare, env, deps, read, write, sha
from scope import metrics
from elftools.elf.elffile import ELFFile
import active_report as ar

base = P("experiments/phase1/results")
old = read(base / "p9.json")["results"]


def baseline(w):
    prepare(w)
    sp.run(
        ["git", "apply", "--no-index", "--unidiff-zero", "-"],
        cwd=w,
        check=True,
        input=P("experiments/p1012/production.patch")
        .read_bytes()
        .replace(b"\r\n", b"\n"),
    )


def run(w, dest, mode):
    if mode == "unified":
        prepare(w)
        for path in (
            "foundation/common/port.rs",
            "foundation/common/lib.rs",
            "systems/irrigation/src/actuator.rs",
            "systems/irrigation/src/event_port.rs",
        ):
            shutil.copyfile(path, w / path)
    else:
        baseline(w)
    act = w / "systems/irrigation/src/actuator.rs"
    if mode == "fixed":
        act.write_text(
            act.read_text().replace(
                "    #[inline(always)]\n    fn drain(", "    fn drain("
            )
        )
    measure(w, dest, mode)

def measure(w, dest, mode):
    all_apps = mode != "fixed"

    def sources(dirs):
        return {
            p.relative_to(w)
            .as_posix(): p.read_bytes()
            .replace(b"\r\n", b"\n")
            .split(b"#[cfg(test)]")[0]
            for d in dirs
            for p in (w / d).rglob("*")
            if p.suffix in (".rs", ".s") and "tests" not in p.parts
        }

    data = {}
    for key, dirs in [
        ("core", ["foundation", "modules/src", "composition/src"]),
        ("wiring", ["systems/irrigation/src"]),
    ]:
        src = sources(dirs)
        data[key] = metrics(src)
    env["P9_ONLY"] = (
        "arm,pc,p9,actuator,monitor,gateway" if all_apps else "arm,p9,actuator"
    )
    rows = json.loads(
        sp.check_output(["node", "experiments/p9/check.mjs", deps], cwd=w, env=env)
    )["results"]
    assert len(rows) == (6 if all_apps else 1)
    out = w / "out"
    write(out / "p9.json", dict(results=rows))
    sp.run([sys.executable, "-B", "experiments/p10/trace.py", w], env=env, check=True)
    for v in rows:
        k = v["role"]
        ref = next(
            x
            for x in old
            if x["role"] == k and x["variant"] == "p9" and x["target"] == v["target"]
        )
        assert all(v[f] == ref[f] for f in ("tx", "fragments", "normalized"))
        if v["rx"] != ref["rx"]:
            assert (
                k != "gateway"
                and v["rx"][:8] == ref["rx"][:8]
                and v["rx"][16:] == ref["rx"][16:]
            )
            v["hello_address"] = [
                int.from_bytes(bytes.fromhex(x["rx"])[4:8], "little") for x in (ref, v)
            ]
        img = w / "target" / v["target"] / "release" / k
        assert sha(img) == v["sha256"]
        arm = v["target"].startswith("thumb")
        with img.open("rb") as f:
            elf = ELFFile(f)
            secs = [s for s in elf.iter_sections() if s["sh_flags"] & 2]
            if k != "gateway":
                (entry,) = elf.get_section_by_name(".symtab").get_symbol_by_name(
                    "tt_stacks"
                )
                assert entry["st_value"] + (16 if arm else 0) == int.from_bytes(
                    bytes.fromhex(v["rx"])[4:8], "little"
                )
            v["code"] = (
                sum(s["sh_size"] for s in secs if s["sh_type"] != "SHT_NOBITS")
                if arm
                else sum(
                    s["p_filesz"]
                    for s in elf.iter_segments()
                    if s["p_type"] == "PT_LOAD"
                )
            )
            v["bss"] = elf.get_section_by_name(".bss")["sh_size"]
            v["stack"] = sum(s["sh_size"] for s in secs if s.name == ".stacks")
            assert not any(
                s.name in ("malloc", "free", "__rust_alloc")
                for s in elf.get_section_by_name(".symtab").iter_symbols()
            )
        print(k, v["code"], v["bss"])
        if arm:
            p = out / ("p9-" + k + ".json")
            r = read(p)
            assert r["meta"]["sha256"] == sha(img)
            assert (
                json.loads(
                    json.dumps(
                        ar.replay(
                            r["meta"],
                            gzip.decompress(p.with_suffix(".gz").read_bytes()),
                        )
                    )
                )
                == r["active"]
            )
            print(k, r["water"], r["active"]["joint"])
            if dest and all_apps and dest != out:
                for suffix in (".json", ".gz"):
                    shutil.copy(p.with_suffix(suffix), dest)
            v["active"] = r["active"]
    data["images"] = rows
    if dest:
        write(dest / (mode + ".json"), data)


if __name__ == "__main__":
    dest = P(sys.argv[1])
    dest.mkdir(exist_ok=True)
    for mode in sys.argv[2:] or ("fixed", "final"):
        assert mode in ("fixed", "final", "unified")
        with tempfile.TemporaryDirectory(prefix="act-", dir=P.home()) as tmp:
            run(P(tmp) / "clean", dest, mode)
