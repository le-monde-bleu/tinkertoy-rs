"""Generate an offline dashboard and machine-readable tables from audited data."""

import json, csv, sys
from pathlib import Path as P

out = P(sys.argv[1]) if len(sys.argv) > 1 else P(__file__).parent / "results"
data = json.loads((out / "summary.json").read_bytes())
with (out / "memory.csv").open("w", encoding="utf8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        [
            "image",
            "flash_B",
            "nonstack_B",
            "budget_B",
            "kernel_median_B",
            "user_median_B",
            "sum_median_B",
            "sum_min_B",
            "sum_max_B",
            "joint_median_B",
            "joint_min_B",
            "joint_max_B",
        ]
    )
    for k, v in data["memory"].items():
        w.writerow(
            [
                k,
                v["flash"],
                v["static"],
                v["budget"],
                v["kernel"]["median"],
                v["user"]["median"],
                *[
                    v[m][x]
                    for m in ("total", "joint")
                    for x in ("median", "min", "max")
                ],
            ]
        )
with (out / "gateway.csv").open("w", encoding="utf8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        [
            "system",
            "metric",
            "unit",
            "median",
            "p95",
            "mean",
            "sd",
            "minimum",
            "maximum",
        ]
    )
    for k, v in data["performance"].items():
        for m, z in dict(rtt=v["rtt"]["stats"], **v["guest"]["stats"]).items():
            w.writerow(
                [
                    k,
                    m,
                    "ms" if m == "rtt" else "instructions",
                    *[
                        z[s]
                        for s in ("median", "p95", "mean", "sd", "minimum", "maximum")
                    ],
                ]
            )
template = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>P22 · 四系统评估</title><style>
body{background:#f4f6f6;color:#172c3b;font:16px/1.6 system-ui;margin:4vw auto;width:min(1050px,94%)}
small,p{color:#486070}small{letter-spacing:1px}h1{margin:6px 0;font-size:clamp(24px,4vw,38px)}h2{font-size:21px}h3{font-size:16px}
section{background:white;border:1px solid #d9e1e3;padding:2vw;margin:18px 0;border-radius:10px}select{font:inherit;border:1px solid #a3b9bc;color:inherit;background:white;border-radius:5px;padding:5px;margin:3px}
.row{display:grid;grid-template-columns:100px auto 82px;align-items:center;gap:10px;font-size:14px;line-height:1.3;margin:9px 0}
b{text-align:right;font-variant-numeric:tabular-nums}i{display:block;height:14px;border-radius:2px}label{font-size:15px}
p{font-size:14px}article{margin-bottom:24px}a{color:#087764}
</style>
<small>ARM CORTEX-M3 · LM3S6965EVB · QEMU 9.2.4 · c6d4740e</small>
<h1>三节点浇水系统的资源与性能</h1>
<p>运行对照采用修正后的 C++。青色为 P22。下方数值均来自本次重建。<a href="memory.csv">内存表</a> · <a href="gateway.csv">性能表</a> · <a href="summary.json">汇总数据</a></p>
<section><h2>节点资源</h2><label>指标 <select id="mem"><option value="flash">Flash</option><option value="static">非栈 RAM</option><option value="budget">含预留栈 RAM</option><option value="kernel">内核栈峰值</option><option value="user">各任务栈峰值之和</option><option value="total">内核与各任务峰值之和</option><option value="joint">联合活动栈峰值</option></select></label>
<div id="nodes"></div><p>单位 B。三个节点使用同一零起点刻度。栈值取三轮中位数，悬停可查看每轮数据。联合峰值包含同一时刻挂起任务占用。预算不等于活动栈。</p></section>
<section><h2>Gateway · 32 B 请求与 54 B 响应</h2>
<label>指标 <select id="speed"><option value="first_to_last">首读至末写</option><option value="receive">接收</option><option value="translate">末读至首写</option><option value="send">发送</option><option value="rtt">串口往返</option></select></label>
<label>统计量 <select id="stat"><option value="median">中位数</option><option value="p95">P95</option><option value="mean">均值</option></select></label>
<div id="perf"></div><p>每组 10 次独立启动，每次预热 10 个请求再测 100 个。指令窗口包含等待和调度。往返时间在关闭插件后另测，不能外推到物理设备。</p></section>
<script>
const data=DATA,el=id=>document.getElementById(id);
const order=["cpp","word","p9","freertos","zephyr"],names=["C++","P22 逐字","P22 批量","FreeRTOS","Zephyr"],colors=["#485d78","#50aca1","#047262","#ba652d","#7860a2"];
function panel(id,title,values,max,precision=0){
const box=document.createElement("article");box.innerHTML="<h3>"+title+"</h3>";
values.forEach((v,i)=>{if(v==null)return;
const num=v.median??v, row=document.createElement("div");row.className="row";
row.innerHTML="<span>"+names[i]+'</span><i style="background:'+colors[i]+';width:'+100*num/max+'%"></i><b>'+num.toFixed(precision)+'</b>';
row.title=v.raw?v.raw.join(" / "):String(num);box.append(row)});el(id).append(box)}
function draw(){
el("nodes").replaceChildren();el("perf").replaceChildren();
const k=el("mem").value, mem=data.memory,vals=Object.values(mem).map(v=>v[k].median??v[k]);
for(const n of ["monitor","actuator","gateway"]){
const a=order.map(t=>mem[t+"-"+n]?.[k]);panel("nodes",n==="gateway"?"Gateway":n==="monitor"?"Monitor":"Actuator",a,Math.max(...vals));
if(n!=="gateway")el("nodes").lastChild.querySelectorAll("span")[1].textContent="P22"}
const m=el("speed").value,s=el("stat").value,rtt=m==="rtt";
const v=order.map(t=>data.performance[t==="p9"?"rust":t]).map(x=>(rtt?x.rtt.stats:x.guest.stats[m])[s]);
panel("perf",rtt?"往返时间（ms）":"客体指令数（条）",v,Math.max(...v),rtt?3:1)}
document.querySelectorAll("select").forEach(s=>s.onchange=draw);draw();
</script></html>"""
(out / "index.html").write_text(
    template.replace("DATA", json.dumps(data)), encoding="utf8", newline="\n"
)
