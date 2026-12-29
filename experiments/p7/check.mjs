import {start, cargo, graph, arm, pc, hash} from "../machine.mjs";
import {join} from "node:path";
import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const results=[];
for(const target of [arm,pc]){
 cargo("build","--frozen","--release","-p","tt-smoke","--bin","p7","--bin","clock","--features","probe","--target",target);
 for(const [bin,expected] of [
 ["p7","P7 MAIN\nP7 WORKER\nP7 REJECT OK\nP7 MAIN ACK3\nP7 WORKER ACK3\nP7 MAIN ACK9\n"],
 ["clock","P7 CLOCK OK\n"]]){
 const image=join(graph.target_directory,target,"release",bin);
 const output=await start(target,image,expected);
 const elf=readFileSync(image);
 const code=["8services12notification13Pair","9scheduler38Multi","6worker17h"];
 const markers=["P7 WORKER","P7 MAIN ACK9",...code].filter(x=>elf.includes(x));
 // A specialized array send may materialize a literal in instructions.
 // start() verifies both messages on UART. Require the three code markers
 // in the full system and reject both code and strings in the clock build.
 if(bin==="clock") assert.deepEqual(markers,[]);
 else assert.deepEqual(markers.filter(x=>code.includes(x)),code);
 results.push({target,bin,output,markers,sha256:hash(image)});
 }
}
console.log(JSON.stringify(results,null,2));
