"""Diagnostic builds only. Mark send paths and exercise const bounds."""

from check import P, baseline, env, sp, shutil, tempfile, ELFFile, write, sys

result = {}
with tempfile.TemporaryDirectory(prefix="act-probe-", dir=P.home()) as tmp:
    w = P(tmp) / "clean"
    baseline(w)
    port = w / "foundation/common/port.rs"
    text = port.read_text()
    for i, (name, anchor) in enumerate(
        [
            ("fixed", "write_chunks::<N>(bytes)"),
            ("dynamic", "write_chunks::<32>(bytes)"),
        ]
    ):
        assert text.count(anchor) == 1
        text = text.replace(anchor, f"probe_{name}(); {anchor}")
        text += f"\n#[inline(never)] fn probe_{name}() {{core::hint::black_box({808+i}u32);}}\n"
    port.write_text(text)
    event = w / "systems/irrigation/src/event_port.rs"
    original = event.read_text()
    for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
        checks = result[target] = {}
        cmd = [
            "cargo",
            "build",
            "--release",
            "--frozen",
            "--target",
            target,
            "-p",
            "tt-irrigation",
            "--features",
            "boot",
        ]
        event.write_text(original)
        sp.run(cmd + ["--bins"], cwd=w, env=env, check=True)
        for role in ("monitor", "actuator", "gateway"):
            with (w / "target" / target / "release" / role).open("rb") as stream:
                names = [
                    s.name
                    for s in ELFFile(stream)
                    .get_section_by_name(".symtab")
                    .iter_symbols()
                ]
                found = [
                    k
                    for k in ("fixed", "dynamic")
                    if any("probe_" + k in n for n in names)
                ]
                assert found == (["dynamic"] if role == "gateway" else ["fixed"]), found
                checks[role] = found
        for n in [1, 32, 0, 33]:
            event.write_text(
                original.replace(
                    "write_fixed(&message(kind, 0))", f"write_fixed(&[kind as u8; {n}])"
                )
            )
            r = sp.run(cmd + ["--bin", "actuator"], cwd=w, env=env, stderr=sp.PIPE)
            if 1 <= n <= 32:
                assert not r.returncode, r.stderr
                checks[str(n)] = "built"
            else:
                assert (
                    r.returncode
                    and b"E0080" in r.stderr
                    and b"N > 0 && N <= 32" in r.stderr
                ), r.stderr
                checks[str(n)] = "E0080"
write(P(sys.argv[1]), result)
