import {boot} from "./vm.mjs";
import assert from "node:assert/strict";
import fs from "node:fs";

async function trial(role) {
    const vm=boot(role);
    let text="", timer;
    try {
        await new Promise((resolve,reject)=>{
            timer=setTimeout(()=>reject(Error(role+" timeout: "+text)),14000);
            vm.add_listener("serial0-output-byte", b=>{
                text+=String.fromCharCode(b);
                if (/PANIC|FAULT/.test(text)) reject(Error(role+" "+text));
                if (text.endsWith("PASS\n")) resolve();
            });
        });
    } finally {
        clearTimeout(timer);
        await vm.destroy();
    }
    const prefix="start parent resume exit\n".repeat(6);
    assert.ok(text.startsWith(prefix),text);
    const lines=text.slice(prefix.length).trim().split("\n");
    assert.equal(lines.length,10);
    const snapshots=[];
    for (let i=0;i<9;i++) {
        const expected=i===8 ? "DROP" : (i%2?"321":"123")+" PIT";
        assert.ok(lines[i].startsWith(expected+" "),lines[i]);
        const stats=lines[i].slice(expected.length+1).split(" ").map(Number);
        assert.equal(stats.length,5);
        assert.ok(stats.every(x=>Number.isSafeInteger(x)&&x>=0));
        const [live,peak,calls,frees,failed]=stats;
        assert.ok(peak>0 && live<=peak && peak<=1024 && calls>=frees && calls>0);
        assert.equal(failed,0);
        assert.equal(live>0,role==="retained" && i<8);
        assert.equal(calls===frees,live===0);
        snapshots.push(stats);
    }
    assert.equal(lines[9],"PASS");
    return {text,snapshots};
}
const results={};
for (const role of ["dynamic","retained"]) {
    for (let i=0;i<3;i++) {
        const run=await trial(role);
        if (i) assert.deepEqual(run,results[role]);
        else results[role]=run;
        console.log(role,i+1,"PASS",run.snapshots[7],run.snapshots[8]);
    }
}
assert.ok(results.retained.snapshots[8][2]<results.dynamic.snapshots[8][2]);
fs.writeFileSync("target/ia32/policies.json",JSON.stringify(results,null,2)+"\n");
process.exit(0);
