// Test-only v86 observer. Read the two stacks at each transmitted byte.
import {boot} from "../../platforms/ia32/vm.mjs";
import net from "node:net";
import fs from "node:fs";
const [image,addr,size,output]=process.argv.slice(2);
const base=Number(addr), length=Number(size);
const server=net.createServer(socket=>{
    server.close();
    socket.setNoDelay(true);
    const vm=boot("pipeline",image);
    socket.pause();
    vm.add_listener("serial1-output-byte",b=>{if(b===82)socket.resume()});
    vm.add_listener("serial0-output-byte",b=>{
        const data=Buffer.from(vm.read_memory(base,length)), frames=[];
        for(let i=0;i+44<=length;i+=4){
            const u=offset=>data.readUInt32LE(i+offset);
            if(u(12)!==base+i+32||u(36)!==8)continue;
            const pc=u(32);
            if(pc<0x100002||pc>=base)continue;
            if(Buffer.from(vm.read_memory(pc-2,2)).toString('hex')!=="cdff")continue;
            const slot=Math.floor(i/4096);
            const args=u(20);
            if(args<base+i+44 || args+12>base+(slot+1)*4096)continue;
            frames.push({slot,offset:i%4096,eax:u(28),pc});
        }
        fs.appendFileSync(output,JSON.stringify({byte:b,frames})+"\n");
        socket.write(Buffer.from([b]));
    });
    socket.on("data", bytes=>vm.serial_send_bytes(0,bytes));
    socket.on("close",()=>process.exit(0));
});
server.listen(0,"127.0.0.1",()=>console.log(server.address().port));
