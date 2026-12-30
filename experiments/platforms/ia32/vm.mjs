import fs from "node:fs";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";

// Keep local images separate from the shared BIOS and emulator.
const local = resolve("target/ia32");
const deps = fs.existsSync(join(local, "node_modules/v86/build/libv86.mjs"))
    ? local : resolve("../tinkertoy-rs-open/target/ia32");
const build = join(deps, "node_modules/v86/build");
const {V86} = await import(pathToFileURL(join(build, "libv86.mjs")));

export function boot(role, elf) {
    const image = path => ({buffer: Uint8Array.from(fs.readFileSync(path)).buffer});
    return new V86({
        wasm_path: join(build, "v86.wasm"),
        bios: image(join(deps, "seabios.bin")),
        multiboot: image(elf ?? join(local, role + ".elf")),
        uart1:true, memory_size:32*1024*1024, autostart:true, disable_jit:true,
    });
}
