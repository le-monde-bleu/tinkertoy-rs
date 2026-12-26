"""Factorial experiment in one fixed workspace. Only the two reviewed Rust files vary."""

import hashlib, io, json, subprocess as sp, sys, tarfile
from pathlib import Path as P

sys.path.insert(0, "tools/n18")
import station

assert __debug__
base = "42628749264c00aac96dac5097da0be5977d4a17"
lab = P("target/n19-ablation")
out = P("results/open-assembly/n19/factors")
lib = P("components/dispatch/src/lib.rs")
entry = P("components/dispatch/entry.rs")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    old = sp.check_output(["git", "show", base + ":" + lib.as_posix()]).decode()
    new = lib.read_text()

    def split(s):
        return s.index("impl<const B: usize> Ready"), s.index("pub struct Context")

    for table, body in enumerate((old, new)):
        a, b = split(body)
        for fast, donor in enumerate((old, new)):
            x, y = split(donor)
            version = body[:a] + donor[x:y] + body[b:]
            yield f"{table}{fast}", version, (
                entry.read_text()
                if table
                else sp.check_output(
                    ["git", "show", base + ":" + entry.as_posix()]
                ).decode()
            )


def main():
    lab.mkdir(exist_ok=True, parents=True)
    out.mkdir(exist_ok=True, parents=True)
    stream = sp.check_output(
        [
            "git",
            "archive",
            base,
            "Cargo.toml",
            "Cargo.lock",
            "src",
            "assembly",
            "components",
            "platforms",
            "examples/n17/station",
            "board.ld",
            "firmware.ld",
        ]
    )
    with tarfile.open(fileobj=io.BytesIO(stream)) as t:
        t.extractall(lab, filter="data")
    for key, body, start in sources():
        p = out / key
        p.mkdir(exist_ok=True)
        station.out = p
        for f, text in [(lib, body), (entry, start)]:
            (lab / f).write_text(text, newline="\n")
        for arch in ("arm", "ia32"):
            for case in ("default", "pair", "eight"):
                tag = arch + "-" + case
                v = station.run(arch, case, lab / "examples/n17/station")
                image = P("target") / ("n18-" + tag) / "monitor.elf"
                with image.open("rb") as file:
                    elf = station.board.ELFFile(file)
                    assert station.sha(image) == v["sha"]
                    syms = elf.get_section_by_name(".symtab").iter_symbols()
                    v["symbols"] = {
                        s.name: s["st_size"]
                        for s in syms
                        if s["st_info"]["type"] == "STT_FUNC" and s["st_size"]
                    }
                v["sources"] = [digest(t.encode()) for t in (body, start)]
                (p / (tag + ".json")).write_text(
                    json.dumps(v, indent=2, sort_keys=True) + "\n", newline="\n"
                )
                print(key, tag, v["sections"].get(".text"), flush=True)


if __name__ == "__main__":
    main()
