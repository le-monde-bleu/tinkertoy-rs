import {start,cargo,graph,arm,pc,hash} from "../machine.mjs";
import {join} from "node:path";
const expected={
 pipeline:"PIPE FIFO 42\n",
 lifecycle:"LIFE 6 RECLAIMED\n",
 thermal:"THERMAL 79 NORMAL\nTHERMAL PREEMPT 2\nTHERMAL 80 RESUMED\nCONTROL RETURNED\n",
 edge:"EDGE A0 STOP B4 RETRY\nEDGE 1 OFF\nTHERMAL PREEMPT 2\nEDGE 2 ON\nEDGE 3 OFF FREE 2 ISOLATED 0\nCONTROL RETURNED\n"
};
const rows=[];
for(const target of [arm,pc]){
 cargo("build","--frozen","--release","-p","tt-workloads","--features","boot","--bins","--target",target);
 for(const [role,receipt] of Object.entries(expected)){
    console.error(role,target);
    const image=join(graph.target_directory,target,"release",role);
    const output=await start(target,image,receipt);
    rows.push({role,target,sha256:hash(image),output});
 }
}
console.log(JSON.stringify(rows));
