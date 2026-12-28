"""Isolate the general task controller's failure diagnostics."""

import factors as f
import sys

path = "src/tasks/controller.rs"
f.out = f.out.parent / "rollback"
f.files.append(path)
f.cases = {
    "stock": ["dynamic"],
    "block": ["dynamic"],
    "rollback": ["dynamic"],
    "inline": ["dynamic", "inline-stage"],
    "joined": ["dynamic"],
}


def changed(name, now, old):
    v = now.copy()
    s = old[path]
    if name != "stock":
        assert s.count("self.stacks.free(allocation).unwrap()") == 2
        s = s.replace(
            "self.stacks.free(allocation).unwrap()",
            "assert!(self.stacks.free(allocation).is_ok())",
        )
    if name in ("rollback", "inline"):
        s = f.lab.replace(
            s,
            "self.stacks.free(s.allocation).unwrap()",
            "assert!(self.stacks.free(s.allocation).is_ok())",
        )
    if name == "joined":
        s = f.lab.splice(
            s,
            "        let Some(sp) = init(&allocation",
            "        self.tasks[id] = Some(Task {",
            """        let prepared = init(&allocation, &mut properties)
            .filter(|s| *s >= allocation.offset() && *s < allocation.offset() + allocation.size())
            .ok_or(Failure::InvalidEntry)
            .and_then(|sp| self.schedule.send(Create(id, level as usize))
                .map(|_| sp).map_err(|_| Failure::NotRunnable));
        let sp = match prepared {
            Ok(sp) => sp,
            Err(reason) => {
                assert!(self.stacks.free(allocation).is_ok());
                return Err(reason);
            }
        };
""",
        )
    v[path] = s
    return v


f.edit = changed
if __name__ == "__main__":
    f.run(sys.argv[1], "recheckx29-")
