import {start,cargo,graph,arm,pc,hash} from "../machine.mjs";
import {join} from "node:path";
const results=[];
for (const target of [arm,pc]){
    cargo("build","--frozen","--release","-p","tt-smoke","--features","boot","--bin","recycle","--target",target);
    const image=join(graph.target_directory,target,"release","recycle");
    const output=await start(target,image,"P14 SUSPEND\nP14 EXIT\nP14 REUSE OK\n");
    results.push({target,sha256:hash(image),output});
}
console.log(JSON.stringify(results));
