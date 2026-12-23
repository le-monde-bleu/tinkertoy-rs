"""Opt-in Lifecycle component assembly. No edits to the SDK or firmware tree."""

from pathlib import Path
import sys, subprocess as sp, shutil, tempfile, json, csv, io

sys.path[:0] = ["tools/route_a", "sdk"]
import model21 as m
import component_model as model
import compose

OUT = Path("results/paper/r33/boards")
source = Path("components/resource-guards/src/guards.rs")


def guarded(nodes):
    data = original(nodes)
    if mode == "base":
        return data
    assert "RoundRobin" in data and "PRE:bool=true" in data
    if mode in ("ready", "both"):
        for name, ctor in [
            ("Lazy<4,L,Levels>", "Lazy::new(Levels)"),
            ("scheduler::Linked<4,L>", "scheduler::Linked::default()"),
        ]:
            if name not in data:
                continue
            assert data.count(ctor) == data.count(name) == 1
            data = data.replace(name, f"guards::CheckedReady<{name},4,L>").replace(
                ctor, f"guards::CheckedReady::new({ctor})"
            )
            break
        else:
            raise ValueError("unsupported queue")
    if mode in ("book", "both"):
        assert (
            data.count("Controller<BookType,") == 1
            and data.count("BookType::new(") == 1
        )
        data = data.replace(
            "Controller<BookType,", "Controller<guards::CheckedBook<BookType,4>,"
        )
        data = data.replace(
            "Allocator::new(BookType::new(",
            "Allocator::new(guards::CheckedBook::new(BookType::new(",
        ).replace("));\n    Tasks::", "),4*SLOT,8));\n    Tasks::")
        assert "4*SLOT,8" in data
    return '#[path="' + source.resolve().as_posix() + '"] mod guards;\n' + data


original = model.generate


def experiment(record):
    lines = []
    specs = [
        ("lazy", "free_list", "terminate", v) for v in ("base", "ready", "book", "both")
    ]
    for q, b, exit in [
        ("linked", "free_list", "terminate"),
        ("lazy", "buddy", "terminate"),
        ("lazy", "free_list", "kill"),
    ]:
        specs.extend((q, b, exit, v) for v in ("base", "both"))
    for q, b, exit, v in specs:
        spec = m.config(dict(queue=q, allocator=b, exit=exit))
        manifest = m.manifest(spec)
        expected = m.oracle(spec["scheduler"])
        for arch in ("arm", "ia32"):
            key = "-".join([q, b, exit, v])
            d = OUT / key / arch
            f = d / "lifecycle.elf"
            if record and not ("--resume" in sys.argv and (d / "trace.json").exists()):
                d.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir="target") as tmp:
                    src = Path(tmp) / "client"
                    sp.run(
                        [sys.executable, "sdk/compose.py", "new", "lifecycle", src],
                        check=True,
                    )
                    (src / "system.toml").write_text(manifest)
                    image = Path("target/lifecycle33/lifecycle.elf")
                    sp.run(
                        [
                            sys.executable,
                            __file__,
                            "compile",
                            v,
                            "build",
                            src,
                            "--platform",
                            arch,
                            "-o",
                            image,
                        ],
                        check=True,
                    )
                    with (
                        m.pc("lifecycle", image)
                        if arch == "ia32"
                        else m.device(image.parent.name, "lifecycle")
                    ) as sock:
                        trace = m.receive(sock, expected.encode())
                    shutil.copyfile(image, f)
                    if arch == "arm":
                        shutil.copyfile(image.with_suffix(".ram"), d / "lifecycle.ram")
                    (d / "system.toml").write_text(manifest, newline="\n")
                    (d / "trace.json").write_text(
                        json.dumps(trace.decode()) + "\n", newline="\n"
                    )
            assert (d / "system.toml").read_text() == manifest and json.loads(
                (d / "trace.json").read_bytes()
            ) == expected
            values = m.sizes(f, arch)
            lines.append([key, arch, *values])
            print("PASS", key, arch, values, flush=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow("case arch file static_or_loaded msp task".split())
    w.writerows(lines)
    file = OUT / "matrix.csv"
    if record:
        file.write_text(buf.getvalue(), newline="\n")
    assert file.read_text() == buf.getvalue()


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:2] == ["compile"]:
        mode = sys.argv[2]
        model.generate = guarded
        sys.argv = ["sdk/compose.py", *sys.argv[3:]]
        compose.main()
    else:
        experiment("--record" in sys.argv)
