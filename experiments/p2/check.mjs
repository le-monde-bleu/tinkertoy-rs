import {start, cargo, graph, edges, tests, arm, pc, hash} from "../machine.mjs";
import {execFileSync} from "node:child_process";
import {join} from "node:path";
const results = [];
for (const mode of ["probe","boot"]) {
    for (const target of [arm,pc]) {
        cargo("build","--frozen","--release","-p","tt-smoke","--bin","p2","--features",mode,"--target",target);
        const image = join(graph.target_directory,target,"release/p2");
        const expected = "P2 BOOT\nP2 RETURN OK\n" + (mode==="probe" ? "P2 REG OK\n" : "");
        const output = await start(target,image,expected);
        results.push({target,mode,output,sha256:hash(image)});
    }
}
console.log(JSON.stringify({
    rustc:execFileSync("rustc", ["-V"], {encoding:"utf8"}).trim(),
    node:process.version, edges, tests, results
},null,2));
