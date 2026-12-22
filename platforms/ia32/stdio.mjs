// Match the SDK's ARM raw binary stdin/stdout contract.
import {boot} from "./vm.mjs";
const vm=boot(null,process.argv[2]);
vm.add_listener("serial0-output-byte",b=>process.stdout.write(Buffer.from([b])));
vm.add_listener("serial1-output-byte",b=>{
    if(b===82)process.stdin.on("data",bytes=>vm.serial_send_bytes(0,bytes));
});
