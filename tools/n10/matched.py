"""Build N9 logic with the original and the open entry in one fixed layout."""

from external import *
from boot import board, measure

records = {}
with tempfile.TemporaryDirectory(prefix="tt10-control-", dir=P.home()) as directory:
    base = P(directory)
    kit = base / "kit"
    # Keep retired machine sources in the frozen N20 Git tree only.
    import io,tarfile
    baseline="db59acc5652f6500239971fa02ec071fa1cbf870"
    def historical(*paths):
        data=sp.check_output(["git","archive",baseline,*paths])
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(kit,filter="data")
    historical("Cargo.toml","src","platforms","systems","board.ld")
    for mode in ["legacy", "native"]:
        p = base / mode
        shutil.copytree("tools/n9/reservoir", p)
        shutil.copytree(src / ".cargo", p / ".cargo")
        if mode == "native":
            kit.rename(base / "historical-kit")
            install(kit)
            historical("systems/field/stage.rs","systems/requests","systems/common/assembly.rs")
            manifest = p / "Cargo.toml"
            body = (
                manifest.read_text()
                .replace("systems/role-build.rs", "assembly/link.rs")
                .replace("systems/field/entry.rs", "assembly/entry.rs")
            )
            body = (
                body[: body.index("[features]")]
                + """[features]
direct=["application/direct"]
[dependencies]
tt-startup={path="../kit/assembly"}
"""
                + body.split("[dependencies]\n")[1]
            )
            manifest.write_text(body)
            with (p / "logic/Cargo.toml").open("a") as f:
                f.write('\ntt-startup={path="../../kit/assembly"}\n')
            # Permanently enable the same two-value check in the logic crate.

            q = p / "logic/Cargo.toml"
            q.write_text(
                q.read_text().replace(
                    "[features]", '[features]\ndefault=["full"]\nfull=[]'
                )
            )
            with (p / "logic/src/lib.rs").open("a") as f:
                f.write(
                    """
#[path="../../../kit/systems/field/stage.rs"]
mod stage;
pub struct System;
impl tt_startup::System for System {
    fn start(mut io: impl tt_startup::Console) -> ! {
        let pair = match stage::run::<Buffer<usize>, Store>(acquire()) {
            Ok(values)=>values,Err(_)=>io.fail(),
        };
        io.send(evaluate(pair));
        loop {core::hint::spin_loop()}
    }
}
"""
                )
        cargo(p, "generate-lockfile", "--offline")
        for a, t in targets.items():
            for case, b in [("direct", 0xA0), ("ack", 0xA1)]:
                key = f"{mode}-{a}-{case}"
                opts = ["--features", "direct"] if case == "direct" else []
                cargo(p, "build", "--release", "--frozen", "--target", t, *opts)
                source = p / "target" / t / "release/water"
                f = P("target/n10") / key / "monitor.elf"
                f.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, f)
                assert sha(f) == sha(source)
                start = (
                    board.message(0, board.stack(f, a))
                    if mode == "legacy" and a == "arm"
                    else b""
                )
                with (
                    board.device("n10/" + key, "monitor")
                    if a == "arm"
                    else board.pc("pipeline", f)
                ) as sock:
                    sock.settimeout(20)
                    trace = board.receive(sock, start + bytes([b]))
                assert trace == start + bytes([b]) and sha(source) == sha(f)
                with f.open("rb") as stream:
                    sections = {
                        s.name: s.data_size
                        for s in board.ELFFile(stream).iter_sections()
                        if s["sh_flags"] & 2
                    }
                records[key] = dict(
                    trace=trace.hex(),
                    sizes=measure(f, a),
                    sections=sections,
                    sha=sha(f),
                )
                print(key, records[key]["sizes"], flush=True)
                save("matched.json", records)
