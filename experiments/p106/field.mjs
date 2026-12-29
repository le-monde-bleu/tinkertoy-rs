import {arm, pc, hash, start} from "../machine.mjs";
import {execFileSync} from "node:child_process";
import {join} from "node:path";

const [cwd, variant] = process.argv.slice(3);
const rows = [];
for (const target of [arm, pc]) {
    const features = variant === "typed" ? "boot,typed" : "boot";
    execFileSync("cargo", ["build","--release","--frozen","--features",features,"--target",target],
        {cwd, stdio:"inherit"});
    const image = join(cwd,"target",target,"release","field");
    const output = await start(target, image, "JOBS OK\n");
    rows.push({target, sha256:hash(image), output});
}
console.log(JSON.stringify(rows));
