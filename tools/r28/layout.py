"""Measure actual target layouts from public static symbol sizes, outside the timed firmware."""

from variants import *


def probe(case):
    with tempfile.TemporaryDirectory(dir="target") as d:
        root, app = fw(d)
        if case in ["D", "Q"]:
            b.prepare(root / "components/control", case, "arm")
        else:
            change(root, case.split("-"))
        types = {
            "ticket": "tt_contracts::identity::Ticket",
            "maybe_ticket": "Option<tt_contracts::identity::Ticket>",
            "ring": "tt_contracts::request::Ring<tt_contracts::identity::Ticket>",
            "channel": "tt_contracts::transfer::Channel<'static,tt_contracts::transfer::Tagged>",
            "loan": "tt_contracts::transfer::Loan<'static,1>",
            "stopped": "tt_contracts::transfer::Stopped<'static,1>",
            "dual": "WithQueue<'static,2,tt_contracts::request::Ring<"
            + ("u16" if case == "Q" else "tt_contracts::identity::Ticket")
            + ">>",
        }
        if case not in ("D", "Q"):
            types["lane"] = "Lane<'static,Ring<Ticket>>"
            types["lease"] = (
                "Lease<'static>"
                if "enum" in case
                else "(Option<Loan<'static,1>>,Option<Stopped<'static,1>>)"
            )
        p = root / CTRL
        with p.open("a", newline="\n") as f:
            for k, t in types.items():
                size = f"core::mem::size_of::<{t}>()"
                f.write(f"\npub static SIZE_{k.upper()}: [u8;{size}]=[0;{size}];\n")
        target = "thumbv7m-none-eabi"
        lib = Path(d) / "libtt_contracts.rlib"
        for args in [
            [
                "--crate-name",
                "tt_contracts",
                "--crate-type",
                "rlib",
                root / "src/contracts/lib.rs",
                "-o",
                lib,
            ],
            [
                "--crate-name",
                "tt_control",
                "--crate-type",
                "lib",
                "--emit=obj",
                "--extern",
                f"tt_contracts={lib}",
                p,
                "-o",
                Path(d) / "probe.o",
            ],
        ]:
            sp.run(
                ["rustc", "--edition", "2021", "--target", target, *args], check=True
            )
        nm = sp.check_output(
            [b.ARM / "arm-none-eabi-nm.exe", "-SC", Path(d) / "probe.o"]
        ).decode()
        names = {
            name.lower(): int(n, 16)
            for n, name in re.findall(
                r"(?m)^\w+ (\w+) \w tt_control::SIZE_([A-Z_]+)", nm
            )
        }
        assert names.keys() == types.keys(), (names, types, nm[:300])
        return dict(case=case, **names)


if __name__ == "__main__":
    rows = [probe(c) for c in ["base", "nz", "enum", "nz-enum-pair", "D", "Q"]]
    with (ROOT / "types.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(rows)
