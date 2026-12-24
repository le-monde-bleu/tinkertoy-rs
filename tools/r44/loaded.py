"""R44 re-review. Compare actual load maps and all loaded bytes; never edit approval data."""

import hashlib, io, json, subprocess as sp, tempfile
from pathlib import Path
from replay import BASE
from certificate import ELFFile, require, REVIEW
import scenario_image as builder
from audit44 import OUT


def loaded(data):
    elf = ELFFile(io.BytesIO(data))
    return elf.header["e_entry"], [
        (s["p_paddr"], s["p_vaddr"], s["p_memsz"], s["p_flags"], s.data())
        for s in elf.iter_segments()
        if s["p_type"] == "PT_LOAD"
    ]


def check():
    old = json.loads(Path("tools/r43/review.json").read_bytes())
    observations = {}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for f in sp.check_output(
            ["git", "ls-tree", "--name-only", "-r", BASE, "src/foundation"], text=True
        ).splitlines():
            p = root / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(sp.check_output(["git", "show", BASE + ":" + f]))
        for key, expected in old.items():
            arch, mode = key.split("-")
            source = Path("tools/r38/clients", mode + ".rs")
            if mode not in ("thread", "event"):
                source = root / "client.rs"
                policy = "tt_foundation::rotate" if mode == "rotate" else mode
                source.write_text(
                    Path("tools/r44/policy.rs")
                    .read_text()
                    .replace("tt_foundation::rotate", policy),
                    newline="\n",
                )

            def build(lib):
                builder.LIB = lib
                out = root / "image.elf"
                builder.build(source, arch, out)
                return out.read_bytes()

            a = build(root / "src/foundation")
            b = build(builder.ROOT / "src/foundation")
            require(hashlib.sha256(a).hexdigest() == expected, key + " baseline")
            require(loaded(a) == loaded(b), key + " load map changed")
            digest = hashlib.sha256(b).hexdigest()
            observations[key] = dict(old=expected, current=digest, identical_load=True)
            print(key, digest, flush=True)
    (OUT / "loaded.json").write_text(
        json.dumps(observations, indent=2) + "\n", newline="\n"
    )
    require(
        {k: v["current"] for k, v in observations.items()} == REVIEW, "review required"
    )


if __name__ == "__main__":
    check()
