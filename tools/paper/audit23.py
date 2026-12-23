"""R23 offline dependency closures, cross-package behavior and rejection tests."""

import hashlib, json, shutil, subprocess as sp, tempfile
from pathlib import Path

OUT = Path("results/paper/r23/downstream")
PKGS = {
    "tt-interfaces": "src/interfaces",
    "tt-contracts": "src/contracts",
    "tt-temperature": "apps/thermal",
    "demo-sampler": "apps/sampler",
    "tt-urgent": "components/urgent",
}
TARGETS = ("thumbv7m-none-eabi", "i686-unknown-linux-gnu")


def cargo(root, *args):
    return sp.check_output(["cargo", *args, "--offline"], cwd=root)


def main(tmp):
    records = {}
    for name, path in PKGS.items():
        root = tmp / path
        if name == "tt-contracts":
            root.mkdir(parents=True)
            for f in [
                "Cargo.toml",
                "lib.rs",
                "tickets.rs",
                "transfer.rs",
                "request.rs",
            ]:
                shutil.copyfile(Path(path, f), root / f)
        else:
            shutil.copytree(
                path, root, ignore=shutil.ignore_patterns("target", "Cargo.lock")
            )
        src = root / (
            "lib.rs"
            if name.startswith(("tt-interfaces", "tt-contracts"))
            else "src/lib.rs"
        )
        assert all(
            x in src.read_text() for x in ("#![no_std]", "#![forbid(unsafe_code)]")
        )
        deps = json.loads(cargo(root, "metadata", "--format-version", "1"))["packages"]
        expect = {name}
        if name in ("demo-sampler", "tt-urgent"):
            expect.add("tt-interfaces")
        assert {p["name"] for p in deps} == expect and len(deps) == len(expect)
        assert all(Path(p["manifest_path"]).is_relative_to(tmp) for p in deps)
        cargo(root, "test", "--lib", "--locked")
        for target in TARGETS:
            cargo(root, "build", "--locked", "--target", target)
        records[name] = dict(
            packages=sorted(expect),
            lock=hashlib.sha256((root / "Cargo.lock").read_bytes()).hexdigest(),
        )
        shutil.copyfile(root / "Cargo.lock", OUT / (name + ".lock"))
    assert not (tmp / "Cargo.toml").exists() and not (tmp / "src/lib.rs").exists()
    probe = tmp / "probe"
    (probe / "src").mkdir(parents=True)
    for full in [False, True]:
        base = Path.cwd() if full else tmp
        manifest = (
            '[package]\nname="probe"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'
        )
        for name, path in PKGS.items():
            manifest += f'{name}={{path="{(base/path).as_posix()}"}}\n'
        if full:
            manifest += (
                f'tinkertoy-rs={{path="{base.as_posix()}",features=["contracts"]}}\n'
            )
        (probe / "Cargo.toml").write_text(manifest, encoding="utf8")
        src = probe / "src/lib.rs"
        src.write_text(
            Path(
                "tools/paper/system23.rs" if full else "tools/paper/channel23.rs"
            ).read_text()
        )
        packages = json.loads(cargo(probe, "metadata", "--format-version", "1"))[
            "packages"
        ]
        assert len(packages) == len(PKGS) + 1 + int(full)
        cargo(probe, "test", "--locked", "--lib")
        if full:
            continue
        for code, body in [
            (
                "E0499",
                "let mut x=[0]; let mut a=Channel::<Tagged>::new(&mut x).unwrap(); let b=Channel::<Tagged>::new(&mut x); a.submit();",
            ),
            (
                "E0382",
                "let mut x=[0]; let mut a=Channel::<Tagged>::new(&mut x).unwrap(); let mut l=a.submit().unwrap(); l.stop(); l.bytes();",
            ),
            (
                "E0308",
                "let mut x=[0]; let mut a=Channel::<Tagged>::new(&mut x).unwrap(); let l=a.submit().unwrap(); a.give_back(l);",
            ),
            ("E0451", "let _=tt_contracts::identity::Ticket{domain:1,serial:core::num::NonZeroU32::new(2).unwrap()};"),
            (
                "E0277",
                "fn requires<T:tt_interfaces::modules::Scheduler<4>>(){} requires::<demo_sampler::App>();",
            ),
        ]:
            src.write_text(
                "#![no_std]\n#![forbid(unsafe_code)]\nuse tt_contracts::transfer::*;\npub fn reject(){"
                + body
                + "}"
            )
            test = sp.run(
                ["cargo", "check", "--locked", "--offline", "--message-format=json"],
                cwd=probe,
                capture_output=True,
            )
            errors = [
                m["code"]["code"]
                for line in test.stdout.splitlines()
                if (m := json.loads(line).get("message"))
                and m["level"] == "error"
                and m["code"]
            ]
            assert test.returncode and set(errors) == {code}, (
                code,
                errors,
                test.stderr,
            )
            records[code] = body
    return dict(targets=TARGETS, checks=records, late_write="pass", system="pass")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir="target") as d:
        data = main(Path(d).resolve())
    (OUT / "isolation.json").write_text(json.dumps(data, indent=2) + "\n", newline="\n")
    print("R23 isolation PASS")
