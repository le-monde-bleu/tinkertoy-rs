import {start,arm,pc,hash} from "../machine.mjs";
import {copyFileSync as copy,readFileSync as read,writeFileSync as write,mkdirSync} from "node:fs";
import {execFileSync} from "node:child_process";
import {join,resolve} from "node:path";
const dir=resolve(process.argv[3]), base="experiments/p3/downstream/";
const routes=process.argv[4]==="routes";
mkdirSync(dir);
mkdirSync(join(dir,"src"));
mkdirSync(join(dir,".cargo"));
for(const [src,dst] of [[base+"Cargo.lock","Cargo.lock"],[".cargo/config.toml",".cargo/config.toml"],
    ["experiments/p5/scan.rs","src/scan.rs"],[routes?"experiments/p10/routes.rs":"experiments/p10/air.rs","src/main.rs"],["experiments/p10/app.rs","src/app.rs"]])
    copy(src,join(dir,dst));
write(join(dir,"Cargo.toml"),read(base+"Cargo.toml","utf8").replaceAll("../../../",process.cwd().replaceAll("\\","/")+"/")
    .replace("[features]","[features]\ncompact=[]\nhooks=[]\ntable=[]\nbasic=[]\nscan=[]\nlocal=[]\npool=[]\nbuddy=[]"));
const rows=[];
for(const target of [arm,pc]) for(const variant of routes?["direct","table","hooks","compact"]:["queue","basic","scan","local","pool","buddy"]){
    execFileSync("cargo",["build","--release","--frozen","--features",["queue","direct"].includes(variant)?"boot":"boot,"+variant,
        "--bin","field","--target",target],{cwd:dir,stdio:"inherit"});
    const image=join(dir,"target",target,"release","field"), dest=join(dir,target+"-"+variant);
    copy(image,dest);
    rows.push({target,variant,sha256:hash(dest),output:await start(target,dest,"AIR OK\n")});
}
console.log(JSON.stringify(rows,null,2));
