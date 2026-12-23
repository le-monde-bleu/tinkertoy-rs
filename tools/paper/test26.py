from build26 import ROOT, SRC, prepare, Path, tempfile, shutil, sp
import itertools, types


def host():
    rows = ["case,words,digest,exhaustion"]
    for label in ["B", "C", "D", "Q", "E", "Q-Shift", "E-Shift"]:
        case = label[0]
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            dst = Path(tmp) / "components/control"
            shutil.copytree("components/control", dst)
            shutil.copytree("src/contracts", Path(tmp) / "src/contracts")
            prepare(dst, case, "host")
            src = (SRC / "test.rs").read_text()
            if case == "Q":
                src = src.replace("identity::Ticket, ", "").replace(
                    "Ring<Ticket>", "Ring<u16>"
                )
            if label.endswith("Shift"):
                src = src.replace("Ring", "Shift")
            (dst / "src/main.rs").write_text(src)
            data = (
                sp.check_output(["cargo", "run", "--release", "--offline"], cwd=dst)
                .decode()
                .strip()
            )
            print(label, data, flush=True)
            rows.append(label + "," + data)
    assert len(set(r.split(",", 1)[1] for r in rows[1:])) == 1, rows
    (ROOT / "behavior.csv").write_text("\n".join(rows) + "\n", newline="\n")


def ablate():
    rows = ["case,foreign_return,foreign_delivery,early_free,return_recovers"]
    for case, file, old, new in [
        ("E", None, None, None),
        (
            "F1",
            "tickets.rs",
            "#[derive(Clone, Copy, Debug, Eq, PartialEq)]",
            "impl PartialEq for Ticket {fn eq(&self,r:&Self)->bool{self.serial==r.serial}}\n#[derive(Clone, Copy, Debug, Eq)]",
        ),
        (
            "F2",
            "transfer.rs",
            "if self.home.is_none() {\n            return;\n        }",
            "",
        ),
    ]:
        with tempfile.TemporaryDirectory(dir="target") as tmp:
            d = Path(tmp) / "contracts"
            shutil.copytree("src/contracts", d)
            if file:
                p = d / file
                code = p.read_text()
                assert code.count(old) == 1
                p.write_text(code.replace(old, new))
            (d / "src").mkdir(exist_ok=True)
            shutil.copyfile(SRC / "f.rs", d / "src/main.rs")
            rows.append(
                case
                + ","
                + sp.check_output(["cargo", "run", "--release", "--offline"], cwd=d)
                .decode()
                .strip()
            )
    print(rows, flush=True)
    assert rows[1:] == [
        "E,false,None,false,true",
        "F1,true,Some([11]),false,true",
        "F2,false,None,true,false",
    ]
    (ROOT / "ablation.csv").write_text("\n".join(rows) + "\n", newline="\n")
    code = Path("sdk/component_model.py").read_text(encoding="utf8")
    rule = 'if r["shared"] and r["buffers"] > 1 and node["implementation"] != "Tagged":'
    assert code.count(rule) == 1
    rows = ["case,queue,protocol,shared,buffers,legal,accepted"]
    for tag, source in [("E", code), ("F3", code.replace(rule, "if False:"))]:
        m = types.ModuleType("model")
        exec(compile(source, "component_model.py", "exec"), m.__dict__)
        for q, p, s, b in itertools.product(
            ["Ring", "Shift"], ["Tagged", "OneShot", "Draining"], [False, True], [1, 2]
        ):
            ok = p == "Tagged" or not s or b == 1
            try:
                m.components(
                    dict(
                        role="sampler",
                        pool="slots",
                        queue=q,
                        protocol=p,
                        shared=s,
                        buffers=b,
                    ),
                    "arm",
                )
                accepted = True
            except ValueError as err:
                assert "wire tags" in str(err)
                accepted = False
            assert accepted == (ok or tag == "F3")
            rows.append(f"{tag},{q},{p},{s},{b},{ok},{accepted}")
    (ROOT / "assembly.csv").write_text("\n".join(rows) + "\n", newline="\n")


if __name__ == "__main__":
    ablate()
    host()
