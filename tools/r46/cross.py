"""Independent 2 x 2 x 2 comparisons in each compatible SDK execution path."""

from pathlib import Path
import sys, json, itertools, tempfile, tomllib, hashlib, subprocess as sp

sys.path[:0] = ["tools/route_a", "sdk", ".emu"]
import model21 as m
import platform20 as board


def run(role, arch):
    folder = Path("target") / ("cross46-" + role + "-" + arch)
    folder.mkdir(exist_ok=True)
    cases = (
        (["round_robin", "feedback"], ["lazy", "linked"])
        if role == "lifecycle"
        else (["multi", "scan"], ["shift", "circular"])
    )
    evidence = []
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        app = Path(temp).resolve() / "custom"
        sp.run([sys.executable, "-B", "sdk/compose.py", "new", role, app], check=True)
        for policy, queue in itertools.product(*cases):
            config = app / "system.toml"
            if role == "lifecycle":
                spec = m.config(dict(policy=policy, levels=2, queue=queue))
                config.write_text(m.manifest(spec))
                dest = folder / (policy + "-" + queue)
                expected = m.oracle(spec["scheduler"])
                image = folder / "lifecycle.elf"
                m.run(app, image, arch, dest, expected)
                observed = json.loads((dest / "trace.json").read_bytes())
                sizes = m.sizes(dest / image.name, arch)
            else:
                base = Path("apps/pipeline/system.toml").read_text()
                config.write_text(
                    base.replace('"scan"', json.dumps(policy)).replace(
                        '"circular"', json.dumps(queue)
                    )
                )
                image = folder / "monitor.elf"
                sp.run(
                    [
                        sys.executable,
                        "-B",
                        "sdk/compose.py",
                        "build",
                        app,
                        "--platform",
                        arch,
                        "-o",
                        image,
                    ],
                    check=True,
                )
                header = board.stack(image, arch) if arch == "arm" else None
                with (
                    board.pc(role, image)
                    if arch == "ia32"
                    else board.device(folder.name, "monitor")
                ) as sock:
                    log = board.exercise_role(sock, role, header)
                observed = log[-1][1]
                expected = "2a"
                if arch == "arm":
                    v = m.report(image)
                    sizes = [v["flash"], v["static_ram"], v["kernel"], max(v["users"])]
                else:
                    sizes = m.sizes(image, arch)
            assert expected == observed
            evidence.append(
                dict(
                    role=role,
                    arch=arch,
                    policy=policy,
                    queue=queue,
                    config=tomllib.loads(config.read_text()),
                    expected=expected,
                    observed=observed,
                    sizes=sizes,
                    sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                )
            )
    (folder / "observations.json").write_text(
        json.dumps(evidence, indent=2) + "\n", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(*sys.argv[1:])
