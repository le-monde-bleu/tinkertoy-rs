"""Check an application workspace that contains no kernel or machine sources."""

import json, shutil, subprocess as sp, tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory(dir="target") as tmp:
        root = Path(tmp)
        for folder in ("applications", "api", "protocol"):
            shutil.copytree(folder, root / folder)
        (root / "Cargo.toml").write_text(
            '[workspace]\nresolver="2"\nmembers=["api","applications/*","protocol"]\n'
        )

        def cargo(*args, **kw):
            return sp.run(["cargo", *args, "--offline"], cwd=root, check=True, **kw)

        metadata = json.loads(
            cargo("metadata", "--format-version", "1", capture_output=True).stdout
        )
        names = {pkg["name"] for pkg in metadata["packages"]}
        assert names == {
            "tt-" + s
            for s in ("api", "protocol", "monitor", "actuator", "gateway", "lifecycle")
        }
        tests = root / "applications/monitor/tests"
        tests.mkdir()
        (tests / "client.rs").write_text(
            """
use tt_api::{Output,Sensor,Threshold};
#[derive(Default)]
struct Client(Vec<Threshold>);
impl Output for Client {fn send(&mut self,_:&[u8])->bool{true}}
impl Sensor for Client{
    fn moisture(&mut self)->u32{29}
    fn post(&mut self,t:Threshold){self.0.push(t)}
    fn replace_reader(&mut self,t:Threshold){self.0.push(t)}
}
#[test]
fn run() {
    let mut client=Client::default();
    tt_monitor::sample(&mut client,Threshold::Dry);
    tt_monitor::notify(&mut client,Threshold::Dry);
    assert_eq!(client.0,[Threshold::Dry,Threshold::Wet]);
}
"""
        )
        cargo("test", "--locked", "-p", "tt-monitor", "--test", "client")
        for target in ("thumbv7m-none-eabi", "i686-unknown-linux-gnu"):
            cargo("build", "--release", "--locked", "--workspace", "--target", target)
        print(
            "PASS standalone client and 4 applications, two target builds without kernel"
        )
        source = root / "applications/monitor/src/lib.rs"
        control = source.read_text(encoding="utf8")
        for dependency in [
            "tinkertoy_rs",
            "tt_scheduler",
            "tt_memory",
            "tt_task",
            "tt_execution",
            "tt_event",
            "tt_services",
        ]:
            source.write_text(
                control + f"\nuse {dependency} as forbidden;\n", encoding="utf8"
            )
            result = sp.run(
                [
                    "cargo",
                    "check",
                    "--locked",
                    "--offline",
                    "-p",
                    "tt-monitor",
                    "--message-format=json",
                ],
                cwd=root,
                capture_output=True,
            )
            errors = [
                r["message"]
                for r in map(json.loads, result.stdout.splitlines())
                if r.get("reason") == "compiler-message"
                and r["message"]["level"] == "error"
            ]
            assert result.returncode and any(
                (e["code"] or {}).get("code") == "E0432" and dependency in e["message"]
                for e in errors
            ), result.stderr
            print("PASS undeclared dependency rejected E0432", dependency)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    main()
