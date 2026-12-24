import {boot} from "../../target/r38/platforms/ia32/vm.mjs";
const vm = boot("custom", process.argv[2]);
let text="";
vm.add_listener("serial0-output-byte",b=>{
    text+=String.fromCharCode(b);
    if(text.endsWith("DONE\n")) process.stdout.write(text,()=>process.exit(0));
});
setTimeout(()=>{console.error("guest timeout",text);process.exit(1)},25000);
