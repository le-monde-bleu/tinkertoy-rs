"""Measure source path contributions without changing the default target flags."""

from pathlib import Path as P
import relations as lab
import json, gzip, sys, io, re, tomllib

m = lab.m
out = P("results/open-assembly/n29/paths")


def analyze(data):
    e = m.board.ELFFile(io.BytesIO(data))
    raw = e.get_section_by_name(".rodata").data()
    paths = re.findall(rb"[A-Z]:[^\x00]{3,240}?\.rs", raw)
    return dict(
        rodata=len(raw),
        text=e.get_section_by_name(".text").data_size,
        paths=len(paths),
        path_bytes=sum(map(len, paths)),
        mapped=raw.count(b"/tt/") + raw.count(b"/tt\\"),
    )


def main():
    out.mkdir(exist_ok=True)
    cfg = tomllib.loads(lab.read("examples/n15/.cargo/config.toml"))
    records = {}
    for suffix in ("near", "longer-scratch-directory"):
        lab.prepare("ia32", "remap29-" + suffix + "-")
        flags = cfg["target"][m.ext.targets["ia32"]]["rustflags"]
        # Extend only this lab copy's exact flag list with the single measured prefix.
        script = m.root / "assembly/link.rs"
        needle = next(
            line.strip()
            for line in lab.read(script).splitlines()
            if "flags.replace" in line
        )
        extra = f"--remap-path-prefix={m.root}=/tt"
        updated = 'format!("{}\\x1f{}", ' + needle[:-1] + ', r"' + extra + '"),'
        lab.put(script, lab.replace(lab.read(script), needle, updated))
        m.ext.env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(
            flags + [f"--remap-path-prefix={m.root}=/tt"]
        )
        for mode in ("debug", "plain"):
            lab.change(mode, m.root)
            key = mode + "-" + suffix
            f = m.build("ia32", [] if mode == "plain" else ["--features", "log"])
            data = f.read_bytes()
            with m.board.pc("edge", f) as sock:
                sock.settimeout(30)
                m.board.receive(sock, b"N27!")
                for cmd, rx in lab.inputs(mode):
                    sock.sendall(bytes.fromhex(cmd))
                    m.board.receive(sock, bytes.fromhex(rx))
            row = dict(
                loaded=m.digest(f),
                sha=m.sha(f),
                sizes=m.measure(f, "ia32"),
                pairs=lab.inputs(mode),
                details=analyze(data),
            )
            print(key, row["sizes"], row["details"], flush=True)
            (out / (key + ".elf.gz")).write_bytes(gzip.compress(data, mtime=0))
            records[key] = row
            lab.put(
                out / "records.json",
                json.dumps(records, sort_keys=True, indent=2) + "\n",
            )


if __name__ == "__main__":
    main()
