import {start,cargo,graph,arm,pc,hash,edges} from "../machine.mjs";
import {join} from "node:path";
import assert from "node:assert/strict";
assert.deepEqual(edges["tt-mixed"],["tt-modules","tt-startup"]);
const results=[];
for(const target of [arm,pc]){
    for(const journal of [true,false]){
        cargo("build","--release","--frozen","-p","tt-mixed","--bin","mixed","--target",target,"--features",journal?"boot,journal":"boot");
        const image=join(graph.target_directory,target,"release","mixed");
        const output=journal?await start(target,image,"MIX TAG RETRY\nMIX LOG 2 ACK\nMIX HOT 80 COOL 22\n"):null;
        results.push({target,journal,output,sha256:hash(image)});
        const {copyFileSync}=await import("node:fs");
        copyFileSync(image,image+(journal?".on":".off"));
    }
}
console.log(JSON.stringify(results));
