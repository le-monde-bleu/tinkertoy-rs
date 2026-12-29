import {start, cargo, graph, arm, pc, hash,tests,edges} from "../machine.mjs";
import {join} from "node:path";
const results=[];
const expected = {
  p2:"A"+"B".repeat(32)+"C".repeat(33)+"D".repeat(65)+"E".repeat(8)+"P2 BOOT\nP2 RETURN OK\nP2 REG OK\n",
  p7:"P7 MAIN\nP7 WORKER\nP7 REJECT OK\nP7 MAIN ACK3\nP7 WORKER ACK3\nP7 MAIN ACK9\n",
  clock:"P7 CLOCK OK\n",
  events:"P8 EVENT 3300\nP8 NESTED\nP8 PARENT OK\nP8 REPLACED\nP8 EVENTS OK\n",
  threads:"P8 MAIN\nP8 THREAD 3300\nP8 PREEMPT RETURN\nP8 RESUMED\nP8 WAKE RETURN\nP8 NINE OK\n"
};
for (const target of [arm,pc]) {
  cargo("build","--frozen","--release","-p","tt-smoke","--bins","--features","probe","--target",target);
  for (const [bin, text] of Object.entries(expected)) {
    const image=join(graph.target_directory,target,"release",bin);
    const output=await start(target,image,text);
    results.push({target,bin,output,sha256:hash(image)});
  }
}
console.log(JSON.stringify({results,tests,edges}));
