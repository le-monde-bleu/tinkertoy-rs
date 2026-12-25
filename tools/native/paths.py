"""Diagnostic only. Normalise source locations to the R36 virtual prefix."""

from boot import OUT, Path, os, csv, compose, hashlib, measure
from freeze import table, R36


def rows(p):
    return list(csv.DictReader(p.open()))


def main():
    base = R36 / "rebuild/regression"
    metas = rows(base / "platforms/matrix.csv")
    lif = rows(base / "model/summary.csv")
    hist = {
        (r["case"], r["arch"]): [
            int(r["file_B"]),
            int(r["static_or_loaded_B"]),
            r["sha256"],
        ]
        for r in metas
    }
    for r in lif:
        if r["case"] == "default":
            hist["lifecycle", r["arch"]] = [
                int(r["flash_or_filesz"]),
                int(r["static_ram_or_memsz"]),
                r["sha256"],
            ]
    root = Path.cwd()
    flag = f"--remap-path-prefix={root}={root.with_name('tinkertoy-rs-clean0036')}"
    data = []
    for r in rows(OUT / "baseline.csv"):
        k = (r["role"], r["arch"])
        if r["mode"] != "default" or k not in hist:
            continue
        role, arch = k
        image = Path("target/n1-paths", arch, role + ".elf")
        opts = (
            ["-Crelocation-model=static", "-Ctarget-feature=-sse,-sse2"]
            if arch == "ia32"
            else []
        )
        os.environ["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(opts + [flag])
        compose.build(Path("apps") / role, image, arch)
        from measure import layout

        size = layout(image)[:2] if arch == "arm" else measure(image, arch)[:2]
        raw = image.read_bytes()
        data.append(
            [
                *k,
                *hist[k][:2],
                r["flash_or_filesz"],
                r["static_or_memsz"],
                *size,
                raw.count(b"tinkertoy-rs-clean0036"),
                int(hist[k][2] == r["sha256"]),
                int(hist[k][2] == hashlib.sha256(raw).hexdigest()),
                hashlib.sha256(raw).hexdigest(),
            ]
        )
    assert len(data) == 12
    table(
        "paths.csv",
        "role arch r36_file r36_memory n1_file n1_memory mapped_file mapped_memory prefix_hits same_original same_mapped mapped_sha256",
        data,
    )


if __name__ == "__main__":
    assert __debug__
    main()
