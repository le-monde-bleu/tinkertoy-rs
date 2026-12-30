"""Same Edge transcript. Only edit temporary copies of the two frozen trees."""

import tempfile, runpy, json, re, sys
from pathlib import Path as P

p = runpy.run_path("experiments/p23/run.py")["stage"].__globals__
from elftools.elf.elffile import ELFFile

p["parts"] += ["experiments/p19/work.mjs"]
out = P("experiments/p25/results")
out.mkdir(exist_ok=True)
extra = "--extra" in sys.argv
rows = (
    [
        x
        for x in json.loads((out / "edge.json").read_text())
        if x["case"] not in ("commit", "inline")
    ]
    if extra
    else []
)
for version, ref in [
    ("P24", "2bb2135c9e3e8064f1a790f341790b5ee81f4450"),
    ("P23", "9f2c465d1caba2955d925551ff6b18c5fa7cf9fd"),
]:
    if extra and version == "P23":
        continue
    with tempfile.TemporaryDirectory(prefix="tt25-", dir=P.home()) as t:
        w = p["w"] = P(t)
        p["base"] = ref
        p["stage"](w, True)
        script = w / "experiments/p19/work.mjs"
        script.write_text(
            script.read_text().replace(
                "Object.entries(expected)", "[['edge',expected.edge]]"
            )
        )
        src = w / "systems/edge/src/main.rs"
        original = src.read_text()
        alarm = w / "systems/shared/alarm.rs"
        raw = alarm.read_text()

        def slim(s):
            return re.sub(
                r"assert_eq!\((.+), (Some\(\w+\)|\d+)\);", r"assert!(\1 == \2);", s
            )

        cases = (
            ["commit", "inline"]
            if extra
            else ["original", "tuple", "system", "both"]
            + (["commit", "inline", "noinline"] if version == "P24" else [])
        )
        app = w / "apps/edge/src/lib.rs"
        app_raw = app.read_text()
        for opt in cases:
            code = original
            if opt == "tuple":
                code = code.replace(
                    "assert_eq!((hot.slot(), hot.client(), hot.sequence()), (0, 0, 4));",
                    "assert!((hot.slot(), hot.client(), hot.sequence()) == (0, 0, 4));",
                )
            if opt in ("system", "both", "noinline"):
                code = slim(
                    code.replace(
                        "assert_eq!((hot.slot(), hot.client(), hot.sequence()), (0, 0, 4));",
                        "assert!((hot.slot(), hot.client(), hot.sequence()) == (0, 0, 4));",
                    )
                )
            if opt == "commit":
                code = code.replace(
                    "assert_eq!(owner.commit", "assert!(owner.commit"
                ).replace(".ok(), Some(", ".ok() == Some(")
            src.write_text(code)
            alarm.write_text(
                slim(raw).replace(
                    "assert_ne!(invoke(CONFIRM, 0), 0);",
                    "assert!(invoke(CONFIRM, 0) != 0);",
                )
                if opt in ("both", "noinline")
                else raw
            )
            if opt in ("noinline", "inline"):
                hint = "never" if opt == "noinline" else "always"
                app.write_text(
                    app_raw.replace("pub fn run(", f"#[inline({hint})]\npub fn run(")
                )
            elif opt == "original":
                assert code == original
            for row in json.loads(
                p["run"]("node", "experiments/p19/work.mjs", p["r"].deps)
            ):
                image = w / "target" / row["target"] / "release/edge"
                p["inspect"](image, row)
                row.update(version=version, case=opt)
                with image.open("rb") as f:
                    symbols = ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                    row["symbols"] = {
                        s.name: s["st_size"]
                        for s in symbols
                        if s["st_info"]["type"] == "STT_FUNC"
                        and s["st_size"]
                        and any(
                            k in s.name
                            for k in (
                                "control",
                                "demo_edge",
                                "assert_failed",
                                "Debug",
                                "fmt17",
                                "5alarm",
                                "try_commit",
                            )
                        )
                    }
                rows.append(row)
p["r"].write(
    out / "edge.json",
    sorted(rows, key=lambda x: (x["version"], x["case"], x["target"])),
)
