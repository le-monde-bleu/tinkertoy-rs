import {start,cargo,graph,arm,pc,hash} from "../machine.mjs";
import {join} from "node:path";
const results=[];
for (const target of [arm,pc]){
    cargo("build","--frozen","--release","-p","tt-sampler","--features","boot","--bin","sampler","--target",target);
    const image=join(graph.target_directory,target,"release","sampler");
    const output=await start(target,image,"P15 TIMEOUT STOP\nP15 FULL RETRY\nP15 B 3300 ONCE\n");
    results.push({target,sha256:hash(image),output});
}
console.log(JSON.stringify(results));
