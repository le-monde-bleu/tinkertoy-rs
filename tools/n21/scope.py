"""Two source denominators. Use Git for N20, never a mutable scratch baseline."""

import hashlib, io, json, re, subprocess, tarfile
from pathlib import Path as P

base = "db59acc5652f6500239971fa02ec071fa1cbf870"
root = P("results/open-assembly")
out = root / "n21"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def code(f, b):
    if f == "assembly/src/lib.rs":
        b = b.split(b"#[cfg(test)]\nmod tests {")[0]
    return [
        l.strip()
        for l in b.decode().splitlines()
        if l.strip() and not l.strip().startswith("//")
    ]


def metrics(d):
    rows = [l for f, b in d.items() for l in code(f, b)]
    text = re.sub(r'"[^"]*"|//[^\n]*', "", "\n".join(rows))
    return dict(
        files=len(d),
        lines=len(rows),
        **{
            k: sum(bool(re.search(p, l)) for l in rows)
            for k, p in dict(
                unsafe=r"\bunsafe\b",
                asm=r"\b(?:global_)?asm!",
                cfg=r"^#\[cfg\(",
                macros="macro_rules!",
                traits=r"\bpub\s+(?:unsafe\s+)?trait\s",
            ).items()
        },
        **{
            k: len(re.findall(p, text))
            for k, p in dict(
                functions=r"\bfn\s+\w+",
                branches=r"\b(?:if|match)\b",
                loops=r"\b(?:while|loop)\b",
                short_circuit=r"&&|\|\|",
            ).items()
        }
    )


def audit():
    prior = json.loads((root / "n20/scope.json").read_bytes())
    areas = "assembly src components host/contract-check/src host/contract-check/open.rs systems platforms examples/n15 apps".split()

    def include(p):
        return (
            p.endswith((".s", ".rs"))
            and not set(P(p).parts) & {"target", "cargo-home", "tests", "downstream"}
            and not p.endswith("/audit.rs")
            and not p.startswith("apps/reference/")
        )

    def norm(b):
        return b.replace(b"\r\n", b"\n")

    data = subprocess.check_output(["git", "archive", base, *areas])
    with tarfile.open(fileobj=io.BytesIO(data)) as t:
        old = {
            m.name: norm(t.extractfile(m).read())
            for m in t
            if m.isfile() and include(m.name)
        }
    current = {}
    for item in areas:
        for p in [P(item)] if P(item).is_file() else P(item).rglob("*"):
            if include(p.as_posix()) and p.is_file():
                current[p.as_posix()] = norm(p.read_bytes())
    for k, h in prior["inputs"].items():
        assert sha(old[k]) == h, k
    narrow = set(prior["inputs"]) | {
        "components/bounded.rs",
        "systems/common/node.rs",
        "systems/common/session.rs",
    }
    scopes = {
        "framework": narrow,
        "extended": old.keys() | current.keys(),
        "foundation": set(prior["foundation_rust"]),
    }
    result = {}
    for k, keys in scopes.items():
        result[k] = {
            t: metrics({p: d[p] for p in d.keys() & keys})
            for t, d in [("before", old), ("after", current)]
        }
    assert result["framework"]["before"]["lines"] == 10771 + 283
    assert not any(p.endswith("machine.rs") for p in current)
    for r in "monitor actuator gateway thermal lifecycle pipeline sampler edge".split():
        folder = P("examples/n15") / r
        assert (
            "systems/common/node.rs" in (folder / "Cargo.toml").read_text()
            and (folder / "system.rs").exists()
        )
    for p, b in current.items():
        if p.startswith(("systems/", "examples/n15/", "apps/", "components/")):
            assert not any(re.search(r"\bunsafe\b", l) for l in code(p, b)), p
    result["sources"] = {p: sha(b) for p, b in current.items()}
    result["removed"] = sorted(old.keys() - current.keys())
    return result


if __name__ == "__main__":
    d = audit()
    print({k: v for k, v in d.items() if k not in ("sources", "removed")})
