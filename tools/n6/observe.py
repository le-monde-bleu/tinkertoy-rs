"""Produce a review candidate only. Never install evidence during a build."""

import os, sys, subprocess, hashlib, json
from pathlib import Path as P

sys.path[:0] = ["tools/n4"]
from replay import boot, recipes

out = P(os.getenv("TT_CHECK_OUT", "results/native/n6"))
out.mkdir(exist_ok=True, parents=True)
binary = P("host/contract-check/target/debug/contract-check.exe")
pairs = dict(
    default="lazy-free_list",
    linked="linked-free_list",
    buddy="lazy-buddy",
    kill="lazy-free_list-kill",
)
targets = dict(arm="thumbv7m-none-eabi", ia32="i686-unknown-linux-gnu")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


if __name__ == "__main__":
    assert __debug__
    lines = [subprocess.check_output([binary, "seal"], text=True).strip()]
    for arch, t in targets.items():
        for name, pair in pairs.items():
            f = P("target/n6") / arch / f"observe-{name}-full.elf"
            assert f.with_suffix(".flags").read_text().split(",")[0].strip() == "full"
            assert "omit" not in f.with_suffix(".cfg").read_text()
            assert f.with_suffix(".csv").read_text().count(",keep,") == 4
            boot(arch, pair, "observe", dict(recipes())[pair], f)
            data = f.with_suffix(".json").read_bytes().replace(b"\r\n", b"\n")
            dest = out / f"{arch}-{pair}.json"
            dest.write_bytes(data)
            lines.append(f"{t}\t{pair}\t{sha(f)}\t{sha(dest)}")
    P("target/n6/candidate.tsv").write_text("\n".join(lines) + "\n", newline="\n")
