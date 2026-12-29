import {start, cargo, graph, arm, pc, hash} from "../machine.mjs";
import {join} from "node:path";
const results=[];
const cases=[
 ["events","P8 EVENT 3300\nP8 NESTED\nP8 PARENT OK\nP8 REPLACED\nP8 EVENTS OK\n"],
 ["threads","P8 MAIN\nP8 THREAD 3300\nP8 PREEMPT RETURN\nP8 RESUMED\nP8 WAKE RETURN\nP8 NINE OK\n"]
];
for(const target of [arm,pc]){
 cargo("build","--frozen","--release","-p","tt-smoke","--bin","threads","--bin","events","--features","probe","--target",target);
 for(const [bin,expected] of cases){
 const image=join(graph.target_directory,target,"release",bin);
 const output=await start(target,image,expected);
 results.push({target,bin,output,sha256:hash(image)});
 }
}
console.log(JSON.stringify(results,null,2));
