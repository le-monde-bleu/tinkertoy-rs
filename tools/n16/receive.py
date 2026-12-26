"""Audit the three isolated builds before handing images to the runner."""

import hashlib, json, re, tarfile, zipfile
from pathlib import Path as P

base = P("target/n16")
out = P("results/open-assembly/n16")
out.mkdir(parents=True, exist_ok=True)
allowed = set(
    "build-script-build build-script-checked build-script-role-build build-script-link build-script-open cargo cc collect2 contract-check ld rust-lld rustc".split()
)
roles = "edge lifecycle pipeline monitor actuator gateway sampler thermal".split()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sums(text):
    return {line.split("  ./", 1)[1]: line[:64] for line in text.splitlines()}


def inspect(log):
    assert (
        "AF_INET" not in log and "execveat(" not in log and "python" not in log.lower()
    )
    programs = sorted(set(re.findall(r'execve\("([^"]+)"', log)))
    assert programs and all(P(p).name in allowed for p in programs), programs
    assert '"build", "--release", "--frozen"' in log
    return programs


def check(phase, arch, read):
    env = read("env.txt").decode()
    assert (
        "CARGO_NET_OFFLINE=true" in env
        and "rustc 1.82.0" in env
        and "cargo 1.82.0" in env
    )
    assert re.findall(r"^\s*(\w+):\s+\d+", env.split("Inter-|")[1], re.M) == ["lo"]
    assert read("source.sha") == read("end.sha")
    src = sums(read("source.sha").decode())
    assert not any(
        p.endswith((".elf", ".py", ".exe", ".dll")) or "target" in P(p).parts
        for p in src
    )
    if phase == "client":
        assert not any(
            set(P(p).parts) & {"apps", "examples", "sdk", ".git", "host"} for p in src
        )
        assert "kit/components/dispatch/entry.rs" in src
    entries = {}
    for line in read("time").decode().splitlines():
        key, ns = line.split()
        h, name = read(key + ".sha").decode().split()
        assert key not in entries and name == key + ".elf" and int(ns) > 0
        entries[key] = dict(
            sha=h, ns=int(ns), exec=inspect(read(key + ".tree").decode())
        )
    expected = set(roles + ["edge-repeat"])
    if phase == "open":
        expected.update("contract-" + k for k in ("auto", "manual", "full", "repeat"))
    if phase == "client":
        expected = set(
            "held event direct held,queue held,pool held,queue,pool held,stats meter meter,queue meter,pool meter,queue,pool alarm fifo held-repeat".split()
        )
    assert expected == entries.keys()
    warm = "held" if phase == "client" else "edge"
    assert entries[warm]["sha"] == entries[warm + "-repeat"]["sha"]
    if phase == "open":
        assert entries["contract-manual"]["sha"] == entries["contract-repeat"]["sha"]
    if phase == "open":
        actions = read("decisions").decode().splitlines()
        assert (
            len(actions) == 3
            and all("ready=keep:" in l for l in actions)
            and any("keep:unmatched" in l for l in actions)
        ), actions
        inspect(read("refusal.tree").decode())
        assert b"manual omission lacks proof: ready" in read("refusal.log")
    return dict(
        sources=len(src),
        source=digest(read("source.sha")),
        compiler=digest(read("compiler.sha")),
        images=entries,
    )


def collect():
    receipt = {}
    with zipfile.ZipFile(out / "isolation.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for phase in ["n8", "open", "client", "compat"]:
            with tarfile.open(
                base / (("open" if phase == "compat" else phase) + ".tar")
            ) as pkg:
                files = {
                    m.name: digest(pkg.extractfile(m).read()) for m in pkg if m.isfile()
                }
            for arch in ["ia32"] if phase == "compat" else ["arm", "ia32"]:
                key = phase + "/" + arch
                d = base / "transfer" / phase / "result" / arch
                data = check(phase, arch, lambda f: (d / f).read_bytes())
                assert files == sums((d / "source.sha").read_text()), key
                receipt[key] = data
                for name, rec in data["images"].items():
                    assert digest((d / (name + ".elf")).read_bytes()) == rec["sha"]
                for p in sorted(d.iterdir()):
                    if p.suffix != ".elf":
                        z.write(p, key + "/" + p.name)
                print(key, len(data["images"]), flush=True)
    assert len({v["compiler"] for v in receipt.values()}) == 1
    (out / "handoff.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", newline="\n"
    )


if __name__ == "__main__":
    assert __debug__
    collect()
