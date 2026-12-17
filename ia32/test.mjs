import {boot} from "./vm.mjs";
const vm=boot("kernel");
let text="";
vm.add_listener("serial0-output-byte",b=>{
 text+=String.fromCharCode(b);
 if(text.endsWith(" RX?")) vm.serial0_send("Z");
 if(text.endsWith("TRAP A>B>A:42 PIT EXIT R3:43 RX? IRQ4 PASS\n")){console.log(text);process.exit(0)}
});
setTimeout(()=>{console.error("IA32 timeout",text);process.exit(1)},20000);

