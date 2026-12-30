// Run from the P9 workspace. The N30 worktree provides pinned simulator tools.
import {V86,v86,qemu,deps,graph,arm,pc,hash,cargo} from "../machine.mjs";
import {createServer} from "node:net";
import {once} from "node:events";
import {spawn,execFileSync} from "node:child_process";
import {readFileSync} from "node:fs";
import {join,dirname,basename,resolve} from "node:path";
import {setTimeout as sleep} from "node:timers/promises";
import assert from "node:assert/strict";

const root=graph.target_directory;
const n30=dirname(deps);
const pinned="b8a2b0b80a55d3ec120711ef7a2f0a07739f6d92";
const git=(...args)=>execFileSync("git",["-C",n30,...args],{encoding:"utf8"}).trim();
const msg=(id,n=0)=>{const b=Buffer.from([87,70,id,0,0,0,0,0]);b.writeUInt32LE(n,4);return b};
const request=n=>Buffer.concat([Buffer.from("05025746396c6f63616c686f7374422766492f6d6f697374757265ff","hex"),msg(0,n).subarray(4)]);
const response=n=>Buffer.concat([Buffer.from("POST /moisture HTTP/1.1\r\nHost: localhost:10086\r\n\r\n"),msg(0,n).subarray(4)]);
const hex=b=>Buffer.from(b).toString("hex");
async function trial(target,role,image,variant){
 const rx=[], tx=[], fragments=[];
 let stop,send,ready=false,failed;
 if(target===arm){
 const listener=createServer();
 listener.listen(0,"127.0.0.1");
 await once(listener,"listening");
 const child=spawn(join(deps,qemu),["-M","lm3s811evb",...(role==="monitor"?["-icount","shift=8,sleep=off"]:[]),"-display","none","-monitor","none","-serial","null","-serial",`tcp:127.0.0.1:${listener.address().port}`,"-kernel",basename(image)],{cwd:dirname(image),windowsHide:true,stdio:["pipe","pipe","inherit"]});
 let socket;
 listener.once("connection",s=>{
 socket=s;s.setNoDelay(true);
 s.on("data",b=>rx.push(...b));
 s.on("error",e=>failed=e.message);
 ready=true;listener.close();
 });
 child.on("exit",code=>failed="QEMU exit "+code);
 child.on("error",e=>failed=e.message);
 stop=()=>{socket?.destroy();listener.close();child.kill()}; send=b=>socket.write(b);
 }else{
 const load=file=>({buffer:Uint8Array.from(readFileSync(file)).buffer});
 const vm=new V86({wasm_path:join(v86,"build/v86.wasm"),bios:load(join(deps,"ia32/seabios.bin")),multiboot:load(image),uart1:true,memory_size:32*1024*1024,autostart:true,disable_jit:true});
 vm.add_listener("serial0-output-byte",b=>rx.push(b));
 vm.add_listener("serial1-output-byte",b=>{if(b===82)ready=true});
 stop=()=>vm.destroy();send=b=>vm.serial0_send(String.fromCharCode(...b));
 }
 async function until(fn){
 const end=Date.now()+(role==="monitor"?20000:6000);
 while(!fn()){if(failed||Date.now()>end)throw Error(failed||"timeout");await sleep(5)}
 }
 let offset=0;
 async function expect(b){
 await until(()=>rx.length>=offset+b.length);
 assert.equal(hex(rx.slice(offset,offset+b.length)),hex(b));
 offset+=b.length;
 }
 async function input(b,cut){
 tx.push(hex(b));fragments.push(cut);
 send(b.subarray(0,cut)); await sleep(12);send(b.subarray(cut));
 }
 try{
 if(role!=="gateway"){
 await expect(msg(Number(role==="actuator")).subarray(0,4));
 await until(()=>rx.length>=8);offset=8;
 if(role==="monitor"){
 await expect(msg(5));
 for(const [i,v] of [65,25,65].entries()){
 await input(msg(3,v),1+i*2);
 await expect(msg(v>50?6:5));
 }
 }else{
 for(let i=0;i<8;i++){
 await input(msg(5),i%7+1);await sleep(30);
 await input(msg(6),7-i%7);await expect(msg(7));
 }
 await input(msg(4,0),4);await sleep(30);
 await input(msg(5),5);await expect(msg(8));
 await input(msg(4,1),2);await sleep(30);
 await input(msg(5),3);await sleep(30);
 await input(msg(6),1);await expect(msg(7));
 }
 }else{
 await until(()=>ready);if(target===arm)await sleep(200);
 for(const [i,n] of [0,1,2,3,4,5,6,7,0x80ffabcd].entries()){
 await input(request(n),1+(i*7)%31);await expect(response(n));
 }
 }
 await sleep(80);
 assert.equal(rx.length,offset);
 const business=Buffer.from(rx);
 if(role!=="gateway")business.fill(0,4,8);
 return {target,role,variant,sha256:hash(image),tx,fragments,rx:hex(rx),normalized:hex(business)};
 }catch(e){throw Error([target,role,variant,e.message,tx.length,hex(rx.slice(-25))].join(" "))}
 finally{stop()}
}

const results=[];
const selected=(v)=>!process.env.P9_ONLY||process.env.P9_ONLY.split(",").includes(v);
for(const target of [arm,pc]){
 if(!selected(target===arm?"arm":"pc"))continue;
 for(const role of ["gateway","actuator","monitor"]){
 if(!selected(role))continue;
 if(selected("p9"))cargo("build","--frozen","--release","-p","tt-"+role,"--features",
    role==="gateway" && process.env.GATEWAY_BATCH==="1" ? "boot,batch" : "boot","--target",target);
 const images={p9:join(root,target,"release",role)};
 if(selected("n30")){
 assert.equal(git("rev-parse","HEAD"),pinned);assert.equal(git("status","--porcelain"),"");
 const out=join(root,"p9-"+role);
 cargo("build","--frozen","--release","--manifest-path",join(n30,"examples/n15",role,"Cargo.toml"),"--target-dir",out,"--target",target);
 images.n30=join(out,target,"release/node");
 }
 if(target===arm){
 const name=role==="actuator"?"cpp-uart-idle":"cpp-uart";
 images.cpp=resolve("results/2026-12-18-acceptance/accept-apps",name+"-"+role+".elf");
 }
 let baseline;
 for(const [v,path] of Object.entries(images)){
 if(!selected(v))continue;
 const variant=v==="cpp"?basename(path):v;
 console.error(target,role,variant);
 const record=await trial(target,role,path,variant);
 baseline??=record.normalized;
 assert.equal(record.normalized,baseline);
 results.push(record);
 }
 }
}
console.log(JSON.stringify({pinned,results},null,2));
