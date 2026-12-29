/* Host driver only. The copied firmware workspace contains no tt-composition. */
import {arm, pc, hash, start} from "../machine.mjs";
import {execFileSync} from "node:child_process";
import {copyFileSync, cpSync, mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {join, resolve} from "node:path";
import assert from "node:assert/strict";

const cwd = join(resolve(process.argv[3]), "isolated");
mkdirSync(cwd);
for (const dir of [".cargo","foundation","modules"])
    cpSync(dir, join(cwd,dir), {recursive:true});
copyFileSync("systems/smoke/src/p7.rs", join(cwd, "main.rs"));
const config = readFileSync("experiments/p3/downstream/Cargo.toml","utf8")
    .replace(/^tt-composition = .*$/m,"")
    .replaceAll("../../../","").replace("src/main.rs","main.rs")
    .replace("[workspace]", '[workspace]\nmembers = ["modules","foundation"]') +
    '\n[workspace.package]\nedition = "2021"\nrust-version = "1.82"\n';
writeFileSync(join(cwd,"Cargo.toml"), config);
const cargo = (...args) => execFileSync("cargo",args,{cwd,encoding:"utf8"});
cargo("generate-lockfile","--offline");
const packages = JSON.parse(cargo("metadata","--frozen","--format-version=1"))
    .packages.map(p=>p.name).sort();
assert.deepEqual(packages,["field-node","tt-modules","tt-startup"]);
const expected = "P7 MAIN\nP7 WORKER\nP7 REJECT OK\nP7 MAIN ACK3\nP7 WORKER ACK3\nP7 MAIN ACK9\n";
const results = [];
for (const target of [arm,pc]) {
    cargo("build","--release","--frozen","--features","boot,tt-startup/register-probe","--target",target);
    const image=join(cwd,"target",target,"release","field");
    results.push({target,sha256:hash(image),output:await start(target,image,expected)});
}
console.log(JSON.stringify({packages,results},null,2));
