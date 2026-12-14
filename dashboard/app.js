(function(){
"use strict";
var report;
var condition=document.getElementById("condition"),category=document.getElementById("category");
function element(id){return document.getElementById(id)}
function set(id,value){element(id).textContent=String(value)}
function option(select,value,label){var item=document.createElement("option");item.value=value;item.textContent=label;select.appendChild(item)}
function rows(name,ability){return report.runs.filter(function(r){return r.condition===name&&(ability==="all"||r.category===ability)})}
function mean(items){return items.length?items.reduce(function(n,r){return n+r.passed},0)/items.length:0}
function percent(n){return (n*100).toFixed(1)+"%"}
function render(){
if(!report)return;
var selected=rows(condition.value,category.value),base=rows("sober",category.value);
var accuracy=mean(selected),delta=(accuracy-mean(base))*100;
set("success-rate",percent(accuracy));
set("success-count",selected.reduce(function(n,r){return n+r.passed},0)+" / "+selected.length+" passed");
set("delta",(delta>0?"+":"")+delta.toFixed(1));
set("trials",selected.length);
set("events",selected.reduce(function(n,r){return n+r.events.length},0));
var graph=element("bars");graph.replaceChildren();
var abilities=category.value==="all"?["reasoning","memory","planning","tool_use","attention","coding"]:[category.value];
abilities.forEach(function(ability){
var row=document.createElement("div");row.className="bar-row";
var name=document.createElement("div");name.className="bar-name";name.textContent=ability.replace("_"," ");
var tracks=document.createElement("div");tracks.className="tracks";
[[mean(rows("sober",ability)),"sober"],[mean(rows(condition.value,ability)),"selected"]].forEach(function(item){
var track=document.createElement("div");track.className="track";
var fill=document.createElement("div");fill.className="fill "+item[1];fill.style.width=item[0]*100+"%";
track.appendChild(fill);tracks.appendChild(track)
});
var score=document.createElement("div");score.className="bar-score";score.textContent=percent(mean(rows(condition.value,ability)));
row.appendChild(name);row.appendChild(tracks);row.appendChild(score);graph.appendChild(row)
});
var metadata=element("metadata");metadata.replaceChildren();
[["AGENT",report.config.model],["DATA TYPE",report.result_kind],["SEED",report.config.seed],
["INTENSITY",report.config.intensity],["REPETITIONS",report.config.repetitions],["TASKS",report.config.tasks]].forEach(function(entry){
var group=document.createElement("div");var label=document.createElement("dt");label.textContent=entry[0];
var value=document.createElement("dd");value.textContent=entry[1];group.appendChild(label);group.appendChild(value);metadata.appendChild(group)
})
}
condition.addEventListener("change",render);category.addEventListener("change",render);
element("export").addEventListener("click",function(){
if(!report)return;
var url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
var a=document.createElement("a");a.href=url;a.download="adbench-results.json";document.body.appendChild(a);a.click();a.remove();
setTimeout(function(){URL.revokeObjectURL(url)},1000)
});
fetch("./data/results.json",{cache:"no-store"}).then(function(response){
if(!response.ok)throw Error("No dataset found. Run python -m adbench run.");
return response.json()
}).then(function(data){
if(!data.runs||!data.config||!data.analysis)throw Error("Invalid benchmark report");
report=data;
Array.from(new Set(data.runs.map(function(r){return r.condition}))).forEach(function(c){option(condition,c,c.toUpperCase())});
Array.from(new Set(data.runs.map(function(r){return r.category}))).forEach(function(c){option(category,c,c.replace("_"," ").toUpperCase())});
if(Array.from(condition.options).some(function(o){return o.value==="cannabis"}))condition.value="cannabis";
set("data-kind",data.result_kind==="synthetic_reference"?"SYNTHETIC FIXTURE":"LIVE MODEL RESULTS");
set("disclaimer",data.disclaimer||"Computational interventions are not pharmacological models.");render()
}).catch(function(error){element("error").hidden=false;set("error",error.message);set("data-kind","NO DATA")})
})();