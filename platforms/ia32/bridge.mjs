import net from "node:net";
import {boot} from "./vm.mjs";

const [role,port,elf] = process.argv.slice(2);
if (!["monitor","actuator","gateway","sampler","thermal","edge","pipeline","lifecycle"].includes(role)) throw Error("invalid role");
const server=net.createServer(socket=>{
    server.close();
    socket.setNoDelay(true);
    const vm=boot(role,elf);
    vm.add_listener("serial0-output-byte", b=>socket.write(Buffer.from([b])));
    socket.pause();
    vm.add_listener("serial1-output-byte",b=>{
        if(b===82)socket.resume();
    });
    socket.on("data", bytes=>vm.serial_send_bytes(0,bytes));
    socket.on("close",()=>process.exit(0));
});
server.listen(Number(port),"127.0.0.1",()=>{
    if(port==="0")console.log(server.address().port);
});
