// Host validation only. Supply the N30 target directory, not its compiled images.
import {spawn, execFileSync} from "node:child_process";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {join, resolve, dirname, basename} from "node:path";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";

const deps = resolve(process.argv[2] ?? "../tinkertoy-rs-open/target");
const arm = "thumbv7m-none-eabi", pc = "i686-unknown-linux-gnu";
const cargo = (...args) => execFileSync("cargo", args, {encoding:"utf8"});
const host = cargo("test","--frozen","--workspace","--lib");
const tests = [...host.matchAll(/^test (.+) \.\.\. ok\r?$/gm)].map(m => m[1]).sort();
assert(tests.some(t => t.endsWith("rejects_invalid_windows_and_payload_overflow")));
const graph = JSON.parse(cargo("metadata", "--format-version=1", "--all-features", "--frozen"));
const names = Object.fromEntries(graph.packages.map(p => [p.id,p.name]));
const edges = Object.fromEntries(graph.resolve.nodes.map(n => [names[n.id],n.dependencies.map(id => names[id]).sort()]));
assert.deepEqual(edges, {"tt-modules":[], "tt-startup":[], "tt-composition":["tt-modules"], "tt-smoke":["tt-composition","tt-modules","tt-startup"]});
const hash = file => createHash("sha256").update(readFileSync(file)).digest("hex");
const pins = JSON.parse(readFileSync("experiments/p1/baseline.json")).n30.historical_tools;
const qemu = "xpack-qemu-arm-9.2.4-1/bin/qemu-system-arm.exe";
for (const file of [qemu,"ia32/seabios.bin","ia32/package-lock.json"])
    assert.equal(hash(join(deps,file)), pins["target/"+file], file);
const v86 = join(deps,"ia32/node_modules/v86");
assert.equal(JSON.parse(readFileSync(join(v86,"package.json"))).version,"0.5.494+g3d290f2");
const {V86} = await import(pathToFileURL(join(v86,"build/libv86.mjs")));

function start(target, image, expected) {
    return new Promise((ok, fail) => {
        let serial = "", done = false, stop = () => {};
        function finish(error) {
            if (done) return;
            done = true;
            clearTimeout(timer);
            stop();
            if (error) fail(new Error(target+" "+error+" output="+JSON.stringify(serial)));
            else ok(serial);
        }
        const timer = setTimeout(() => finish("timeout"), 12000);
        function receive(chunk) {
            serial += chunk;
            if (!expected.startsWith(serial)) finish("unexpected UART");
            else if (serial === expected) finish();
        }
        if (target === arm) {
            const child = spawn(join(deps,qemu), ["-M","lm3s811evb","-display","none","-monitor","none",
                "-serial","null","-serial","stdio","-kernel",basename(image)], {cwd:dirname(image),windowsHide:true,stdio:["pipe","pipe","inherit"]});
            stop = () => child.kill();
            child.stdout.on("data", b => receive(b.toString("ascii")));
            child.on("error",finish);
            child.on("exit",code => finish("QEMU exited "+code));
        } else {
            const load = file => ({buffer:Uint8Array.from(readFileSync(file)).buffer});
            const vm = new V86({wasm_path:join(v86,"build/v86.wasm"),bios:load(join(deps,"ia32/seabios.bin")),
                multiboot:load(image), uart1:true, memory_size:32*1024*1024, autostart:true, disable_jit:true});
            stop = () => vm.destroy();
            vm.add_listener("serial0-output-byte", b => receive(String.fromCharCode(b)));
        }
    });
}

const results = [];
for (const mode of ["probe","boot"]) {
    for (const target of [arm,pc]) {
        cargo("build","--frozen","--release","-p","tt-smoke","--bin","p2","--features",mode,"--target",target);
        const image = join(graph.target_directory,target,"release/p2");
        const expected = "P2 BOOT\nP2 RETURN OK\n" + (mode==="probe" ? "P2 REG OK\n" : "");
        const output = await start(target,image,expected);
        results.push({target,mode,output,sha256:hash(image)});
    }
}
console.log(JSON.stringify({
    rustc:execFileSync("rustc", ["-V"], {encoding:"utf8"}).trim(),
    node:process.version, edges, tests, results
},null,2));
