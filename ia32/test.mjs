import {V86} from "../target/ia32/node_modules/v86/build/libv86.mjs";
import fs from "node:fs";
const image=name=>({buffer:Uint8Array.from(fs.readFileSync("target/ia32/"+name)).buffer});
const vm=new V86({
 wasm_path:"target/ia32/node_modules/v86/build/v86.wasm",
 bios:image("seabios.bin"),multiboot:image("kernel.elf"),
 memory_size:32*1024*1024,autostart:true,disable_jit:true,
});
let text="";
vm.add_listener("serial0-output-byte",b=>{
 text+=String.fromCharCode(b);
 if(text.endsWith(" RX?")) vm.serial0_send("Z");
 if(text.endsWith("TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS\n")){console.log(text);process.exit(0)}
});
setTimeout(()=>{console.error("IA32 timeout",text);process.exit(1)},20000);

