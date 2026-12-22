import {V86} from "../target/ia32/node_modules/v86/build/libv86.mjs";
import fs from "node:fs";
export function boot(role) {
    const image = name => ({buffer:Uint8Array.from(fs.readFileSync((process.env.TT_EVENT_VARIANT === "compact" && ["monitor.elf","actuator.elf"].includes(name) ? "target/p5-pc/" : "target/ia32/")+name)).buffer});
    return new V86({
        wasm_path:"target/ia32/node_modules/v86/build/v86.wasm",
        bios:image("seabios.bin"), multiboot:image(role+".elf"),
        uart1:true, memory_size:32*1024*1024, autostart:true, disable_jit:true,
    });
}
