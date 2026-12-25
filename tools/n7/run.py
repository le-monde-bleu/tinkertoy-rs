"""External comparison harness only. Native firmware never calls this file."""

from pathlib import Path as P
import sys, json, hashlib, shutil, tempfile

sys.path[:0] = ["tools", "tools/route_a", "tools/paper", "sdk"]
import platform20 as board, compose
from compare23 import measure


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(a, k, legacy):
    r = (
        "gateway"
        if k in ("compact", "fmt")
        else "thermal" if k in ("urgent", "fifo-plain") else "pipeline"
    )
    d = P("target/n7") / a
    f = d / (("sdk-" if legacy else "") + k + ".elf")
    if legacy:
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            app = P("apps") / r
            if k == "fmt":
                app = P(tmp).resolve() / r
                compose.create(r, app)
                (app / "system.toml").write_text('role="gateway"\nformatter="fmt"\n')
            compose.build(app, f.resolve(), a)
    else:
        assert digest(f) == f.with_suffix(".sha").read_text().strip()
    w = P("target") / ("probe7-" + a)
    w.mkdir(exist_ok=True)
    image = w / "monitor.elf"
    shutil.copyfile(f, image)
    assert digest(f) == digest(image)
    sp = (
        board.stack(image, a)
        if r == "thermal" or (r == "pipeline" and a == "arm")
        else None
    )
    log = []
    with board.device(w.name, "monitor") if a == "arm" else board.pc(r, image) as s:
        s.settimeout(18)

        def step(rx, tx=b""):
            if tx:
                s.sendall(tx)
            log.append([tx.hex(), board.receive(s, rx).hex()])

        if r == "gateway":
            log = board.exercise_role(s, r, None)
        elif r == "thermal":
            step(board.message(15, sp))
            for tx, rx in json.loads(
                (
                    P("results/paper/r23/downstream") / a / "thermal/frames.json"
                ).read_bytes()
            )[1:]:
                reply = bytes.fromhex(rx)
                if k == "fifo-plain" and len(reply) == 16:
                    reply = reply[8:] + reply[:8]
                step(reply, bytes.fromhex(tx))
        else:
            if sp is not None:
                step(board.message(0, sp))
            step(bytes([153]))
    sizes = measure(image, a)
    with f.open("rb") as stream:
        sections = {
            x.name: x.data_size
            for x in board.ELFFile(stream).iter_sections()
            if x.name in (".text", ".rodata", ".data", ".bss")
        }
    result = dict(
        role=r,
        case=k,
        legacy=legacy,
        arch=a,
        sha256=digest(f),
        sizes=sizes,
        trace=log,
        sections=sections,
    )
    print(a, k, legacy, sizes, flush=True)
    f.with_suffix(".json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    assert __debug__
    arch, group = sys.argv[1:]
    for k in (
        ["compact", "fmt", "urgent"]
        if group != "clients"
        else ["fifo-plain"]
        + [x + "-" + y for x in ("base", "queue", "pool") for y in ("plain", "full")]
    ):
        run(arch, k, group == "sdk")
