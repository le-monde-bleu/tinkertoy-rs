"""N3 measurements only. Never compiles a native image."""

import json, sys, shutil, hashlib, tempfile, subprocess
from pathlib import Path

sys.path[:0] = ["tools/n2"]
from replay import inspect, board, digest, measure
import catalog, compose

TEMP = Path("target/n3")
REF = json.loads(Path("results/native/n1/traces.json").read_bytes())


def capture(role, arch, source, tag):
    folder = Path("target", "n3-" + tag + "-" + arch)
    folder.mkdir(exist_ok=True)
    image = folder / "monitor.elf"
    shutil.copyfile(source, image)
    info = inspect(image, arch)
    assert info["sha256"] == digest(source)
    header = board.stack(image, arch) if arch == "arm" or role != "pipeline" else None
    with (
        board.device(folder.name, "monitor") if arch == "arm" else board.pc(role, image)
    ) as sock:
        sock.settimeout(16)
        frames = board.exercise_role(sock, role, header)
    ref = REF[role + "/" + arch + "/default"]
    if header is not None:
        # Validate against the actual ELF layout, not a different configuration.
        assert frames[1:] == ref[1:] and frames[0][1][:8] == ref[0][1][:8]
    else:
        assert frames == ref, (frames, ref)
    return dict(info, frames=frames, sizes=measure(image, arch))


def native(role, arch):
    key = role + "-" + arch
    folder = TEMP / key
    builds = json.loads((folder / "records.json").read_bytes())
    role = role.removeprefix("iso-")
    assert len(builds) == (
        1
        if key.startswith("iso-")
        else dict(pipeline=32, monitor=2, actuator=3, client=1, bridge=1)[role]
    )
    for b in builds:
        idx = b["case"]
        actual = role if role in ("monitor", "actuator") else "pipeline"
        rec = capture(actual, arch, folder / f"{idx}.elf", role)
        assert b["sha256"] == rec["sha256"]
        print(key, idx, rec["sizes"], flush=True)
        (folder / f"{idx}.json").write_text(
            json.dumps(dict(b, **rec), indent=2) + "\n", newline="\n"
        )


def reference(arch):
    folder = TEMP / ("legacy-" + arch)
    folder.mkdir(parents=True, exist_ok=True)
    for role in ("pipeline", "monitor", "actuator"):
        for variant in (
            ["default"]
            if role == "pipeline"
            else ["default", "replace"] + (["fixed"] if role == "actuator" else [])
        ):
            with tempfile.TemporaryDirectory(dir="target") as tmp:
                app = Path("apps") / role
                if variant != "default":
                    app = Path(tmp) / role
                    compose.create(role, app)
                    path = app / "system.toml"
                    path.write_text(
                        path.read_text().replace('"full"', json.dumps(variant))
                    )
                image = folder / f"{role}-{variant}.elf"
                compose.build(app, image, arch)
                rec = capture(role, arch, image, "sdk")
                image.with_suffix(".json").write_text(
                    json.dumps(rec, indent=2) + "\n", newline="\n"
                )
                print(role, variant, rec["sizes"], flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    for role in sys.argv[2:]:
        if role == "sdk":
            reference(sys.argv[1])
        else:
            native(role, sys.argv[1])
