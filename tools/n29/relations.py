"""Ablations are isolated downstream fixtures. Never patch the production tree."""

import sys, json, gzip, shutil, hashlib, importlib.util, subprocess as sp
from pathlib import Path as P

assert __debug__
spec = importlib.util.spec_from_file_location("exported", "target/n29run/new-mixed.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
out = P("results/open-assembly/n29/relations")
out.mkdir(exist_ok=True, parents=True)


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def splice(s, start, end, new):
    i = s.index(start)
    return s[:i] + new + s[s.index(end, i) :]


def read(p):
    return P(p).read_text(encoding="utf8")


def put(p, s):
    if not p.exists() or read(p) != s:
        p.write_text(s, encoding="utf8", newline="\n")


def inputs(mode):
    pairs = m.oracle(mode != "plain")
    if mode == "nostage":
        for i, (x, y) in enumerate(pairs):
            if x in ["0201004f", "02040005"]:
                pairs[i] = [b[:-2] + f"{int(b[-2:],16)+2:02x}" for b in [x, y]]
    if mode == "direct":
        # Only two pre-acquired, owned samples. No endpoint timeout or cancellation.
        pairs = [
            p
            for i, p in enumerate(pairs)
            if i in [2, 4, 5, 6, 7, 8, 9, 22, 23] or i >= 24
        ]
    if mode == "local":
        pairs = [p for i, p in enumerate(pairs) if i not in (5, 6, 24)]
    return pairs


modes = ["full", "plain", "direct", "nostage", "local", "central", "debug"]
sites = {
    "endpoint": (
        "src/services/interaction.rs",
        "pub fn begin(&mut self, client: u8, ticks: u16)",
    ),
    "stage": ("src/system/modules.rs", "impl<C: Tasks> Step for Inline<C>"),
    "session": (
        "components/control/src/lib.rs",
        "impl<const N: usize> Session for ClosedSession<N>",
    ),
    "channel": (
        "src/contracts/transfer.rs",
        "pub fn give_back(&mut self, loan: Stopped<'a, N>)",
    ),
}
absent = dict(
    plain="channel",
    direct="endpoint",
    nostage="stage",
    local="session",
    central="channel",
)


def change(mode, root):
    p = root / "tools/n27/client/src"
    lib = read("tools/n27/client/src/lib.rs")
    journal = read("tools/n27/client/src/journal.rs")
    if mode != "debug":
        journal = replace(
            journal,
            "self.port.give_back(self.stopped.take()?).unwrap()",
            "assert!(self.port.give_back(self.stopped.take()?).is_ok())",
        )
    if mode == "central":
        journal = read("tools/n29/central.rs")
        for k in ("base", "gate", "epoch"):
            put(p / (k + ".rs"), read("tools/n28/central/src/" + k + ".rs"))
    if mode == "direct":
        lib = replace(lib, "link: Link,", "link: Option<u8>,")
        lib = replace(lib, "link: Link::connect::<CleanSession>(),", "link: None,")
        lib = splice(
            lib,
            "            1 => self.link.begin",
            "            5 if",
            """            2 if id != 0 && v <= 125 && self.link.is_none() => {
                self.link = Some(v);
                Some((id, v))
            }
""",
        )
        lib = splice(
            lib,
            "        let m = self.link.receive()?;",
            "                // Endpoint",
            "        let x = self.link.take()?;\n",
        )
        lib = splice(
            lib,
            "                Some((k, y))",
            "\n#[cfg(test)]",
            "        Some((k,y))\n    }\n}\n",
        )
    if mode == "nostage":
        lib = splice(
            lib,
            "struct Calibrate",
            "pub struct Loop",
            "struct Owned;\nimpl Step for Owned { fn process(&mut self,x:u8)->u8{x} }\n",
        )
        lib = replace(
            lib, "Calibrate(<InlineStage as Stage<Tasks>>::bind(storage))", "Owned"
        )
    if mode == "local":
        lib = replace(lib, "control: ClosedSession<1>,", "control: Option<u8>,")
        lib = replace(lib, "control: ClosedSession::default(),", "control: None,")
        lib = splice(
            lib,
            "            12 if self.control",
            '            #[cfg(feature = "log")]\n            7..=',
            """            6 if id!=0 && self.pending && id==self.sequence => {
                self.control.and_then(|value| {
                    log.reserve(id,value)?;
                    self.hot=value>=80;
                    self.control=None;
                    self.pending=false;
                    Some((id,self.hot as u8))
                })
            }
""",
        )
        lib = splice(
            lib,
            "                for (op, v)",
            "                self.sequence",
            "                self.control=Some(y);\n",
        )
    put(p / "lib.rs", lib)
    put(p / "journal.rs", journal)
    fname = "plain" if mode == "plain" else "log"
    (p.parent / (fname + ".bin")).write_bytes(
        bytes.fromhex("".join(x + y for x, y in inputs(mode)))
    )


def marker(root, key, on):
    path, anchor = sites[key]
    s = read(path)
    if on:
        start = s.index(anchor)
        if anchor.startswith("impl"):
            start = s.index("fn ", start)
        i = s.index("{", start) + 1
        s = (
            s[:i]
            + f" core::hint::black_box({729000100+list(sites).index(key)}u32); "
            + s[i:]
        )
    put(root / path, s)


def build(a, mode, ir=False):
    flags = [] if mode == "plain" else ["--features", "log"]
    if not ir:
        return m.build(a, flags)
    t = m.ext.targets[a]
    cache = m.root / ("cache-" + a)
    m.ext.cargo(
        m.node,
        "rustc",
        "--release",
        "--frozen",
        "--target",
        t,
        *flags,
        "--",
        "--emit=llvm-ir,link",
        extra={"CARGO_TARGET_DIR": str(cache)},
    )
    d = cache / t / "release"
    return d / "station", max(
        (d / "deps").glob("station-*.ll"), key=lambda p: p.stat().st_mtime_ns
    )


def prepare(a, prefix):
    m.root = (P("target") / (prefix + a)).resolve()
    for f in (
        "src",
        "components/fixed",
        "components/scan",
        "components/control",
        "assembly",
        "platforms/arm/board",
        "platforms/ia32",
        "systems/common",
        "tools/n27/client",
        "tools/n27/node",
        "tools/n27/writer",
    ):
        shutil.copytree(
            f,
            m.root / f,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("target", "cargo-home"),
        )
    m.node = m.root / "tools/n27/node"
    shutil.copytree("examples/n15/.cargo", m.node / ".cargo", dirs_exist_ok=True)
    shutil.copyfile("board.ld", m.root / "board.ld")
    put(m.root / "Cargo.toml", read("Cargo.toml").split("[[example]]")[0])


def run(a, prefix="r29-"):
    prepare(a, prefix)
    rows = {}
    for mode in modes:
        change(mode, m.root)
        key = a + "-" + mode
        w = P("target") / ("trial29-" + key)
        w.mkdir(exist_ok=True)
        f = w / "monitor.elf"
        shutil.copyfile(build(a, mode), f)
        pairs = inputs(mode)
        with (
            m.board.device(w.name, "monitor") if a == "arm" else m.board.pc("edge", f)
        ) as sock:
            sock.settimeout(35)
            m.board.receive(sock, b"N27!")
            for tx, rx in pairs:
                sock.sendall(bytes.fromhex(tx))
                try:
                    m.board.receive(sock, bytes.fromhex(rx))
                except Exception as err:
                    raise AssertionError((key, tx, rx)) from err
        h = m.digest(f)
        sizes = m.measure(f, a)
        for suffix in [".elf", ".ram"] if a == "arm" else [".elf"]:
            (out / (key + suffix + ".gz")).write_bytes(
                gzip.compress(f.with_suffix(suffix).read_bytes(), mtime=0)
            )
        image, ir = build(a, mode, True)
        assert m.digest(image) == h, key
        (out / (key + ".ll.gz")).write_bytes(gzip.compress(ir.read_bytes(), mtime=0))
        row = dict(
            pairs=pairs, sizes=sizes, loaded=h, sha=m.sha(f), ir=m.sha(ir), probes={}
        )
        if a == "arm":
            for name, cmd in [
                ("host", ["cargo"]),
                ("miri", ["cargo", "+nightly-2025-02-01", "miri"]),
            ]:
                text = m.command(
                    m.node.parent / "client",
                    *cmd,
                    "test",
                    "--frozen",
                    "--lib",
                    *([] if mode == "plain" else ["--features", "log"]),
                    "--",
                    "--test-threads=1",
                )
                assert "1 passed; 0 failed" in text
                row[name] = next(
                    l for l in text.splitlines() if l.startswith("test result:")
                )
        for k in sites if mode == "full" else [absent[mode]] if mode in absent else []:
            try:
                marker(m.root, k, True)
                result = m.digest(build(a, mode))
                assert (result != h) == (mode == "full"), (a, k, mode)
                row["probes"][k] = result
            finally:
                marker(m.root, k, False)
        print(key, sizes, flush=True)
        rows[mode] = row
        put(out / (a + ".json"), json.dumps(rows, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    run(sys.argv[1])
