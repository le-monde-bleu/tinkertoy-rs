import {boot} from "./vm.mjs";
import fs from "node:fs";
import assert from "node:assert/strict";
import {setTimeout as wait} from "node:timers/promises";

const vectors = JSON.parse(fs.readFileSync(0,"utf8"));
const {headers, levels, water, alerts, requests, replies} = vectors;
const [dry, wet, ack, empty] = alerts;

function start(role) {
    const vm=boot(role);
    const queue = [];
    const ready = new Promise(resolve=>vm.add_listener("serial1-output-byte",b=>{
        if(b===82)resolve();
    }));
    vm.add_listener("serial0-output-byte", b => queue.push(b));
    return {
        ready,
        send(hex) {vm.serial_send_bytes(0,Buffer.from(hex,"hex"));},
        async read(expected, size=expected.length/2) {
            const until = Date.now()+15000;
            while(queue.length<size && Date.now()<until) await wait(10);
            const actual = Buffer.from(queue.splice(0,size)).toString("hex");
            assert.equal(actual.length,size*2,role+" timeout: "+actual);
            assert.equal(actual.slice(0,expected.length),expected,role+" got "+actual);
            return actual;
        },
        async quiet(ms) {
            await wait(ms);
            assert.equal(queue.length,0,role+" unexpected: "+Buffer.from(queue).toString("hex"));
        }
    };
}

const life=start("lifecycle");
await life.read(Buffer.from("start parent resume exit\n".repeat(6)+"PASS\n").toString("hex"));
console.log("Lifecycle rollback, preemption, block, wake and stack reuse x6 PASS");
const m=start("monitor"), a=start("actuator"), g=start("gateway");
await Promise.all([g.ready,m.ready,a.ready,m.read(headers[0],8),a.read(headers[1],8)]);
console.log("Monitor + Actuator boot PASS");
a.send(await m.read(dry));
m.send(levels[0]);
await m.quiet(400);
m.send(levels[1]);
a.send(await m.read(wet));
await a.read(ack);
console.log("dry -> open, 50/51 -> wet -> close -> ACK PASS");
a.send(wet);
await a.quiet(150);
a.send(water[0]);
m.send(levels[2]);
await m.quiet(400);
m.send(levels[3]);
a.send(await m.read(dry));
await a.read(empty);
a.send(water[1]);
a.send(dry);
m.send(levels[4]);
a.send(await m.read(wet));
await a.read(ack);
console.log("duplicate close, 30/29, EMPTY, refill and ACK PASS");

g.send("00".repeat(32));
await g.quiet(100);
for(let i=0;i<3;i++) {
    for(let offset=0;offset<64;offset+=16) {
        g.send(requests[i].slice(offset,offset+16));
        if(offset<48) await g.quiet(30);
    }
    await g.read(replies[i]);
}
g.send(requests.slice(3,6).join(""));
await g.read(replies.slice(3,6).join(""));
g.send(requests[6]);
await g.read(replies[6]);
await g.quiet(50);
console.log("Gateway malformed, fragments, 3-frame burst and binary payload PASS");
process.exit(0);
