"use strict";
const rows = JSON.parse(document.querySelector("#sales-data").textContent);
const charts = {
  month: "Monthly revenue", branch: "Revenue by branch", product: "Product performance",
  category: "Revenue by category", segment: "Orders by customer segment"
};
const storageKey = "business-sales.report-layout.v1";
const keys = Object.keys(charts);
let order = keys.slice(), visible = new Set(keys), dragged = null;
try {
  const saved = JSON.parse(localStorage.getItem(storageKey));
  if (saved && Array.isArray(saved.order) && Array.isArray(saved.visible)) {
    order = [...new Set([...saved.order.filter(k => keys.includes(k)), ...keys])];
    visible = new Set(saved.visible.filter(k => keys.includes(k)));
  }
} catch { /* Storage may be disabled for local files. */ }
const $ = id => document.getElementById(id);
function el(tag, text, cls) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (cls) item.className = cls;
  return item;
}
const number = new Intl.NumberFormat("en-US");
const money = new Intl.NumberFormat("en-US", {maximumFractionDigits:0});
const riel = cents => "៛" + money.format(cents / 100);
const filters = {};
for (const [key, label] of Object.entries({month:"Month", branch:"Branch",category:"Category"})) {
  const wrap = el("label", label), input = el("select");
  input.append(new Option("All " + ({month:"months",branch:"branches",category:"categories"})[key], ""));
  for (const value of [...new Set(rows.map(r => r[key]))].sort()) input.append(new Option(value,value));
  filters[key] = input;
  input.onchange = refresh;
  wrap.append(input); $("filters").append(wrap);
}
const choices = {};
for (const key of keys) {
  const wrap = el("label"), input = el("input");
  input.type = "checkbox"; input.checked = visible.has(key); choices[key] = input;
  input.onchange = () => {
    if (input.checked) visible.add(key); else visible.delete(key);
    layoutChanged();
  };
  wrap.append(input, charts[key]); $("choices").append(wrap);
}
$("all").onclick = () => {
  visible = new Set(keys);
  Object.values(choices).forEach(input => {input.checked = true;});
  layoutChanged();
};
$("reset").onclick = () => {Object.values(filters).forEach(input => {input.value = "";}); refresh();};
let sums;
function refresh() {
  sums = Object.fromEntries(keys.map(k => [k,new Map()]));
  let cents=0, units=0, orders=0;
  const active = Object.entries(filters).filter(([,input]) => input.value);
  for (const row of rows) {
    if (active.some(([k,input]) => row[k] !== input.value)) continue;
    cents += row.cents; units += row.units; orders += row.orders;
    for (const k of keys) {
      const map = sums[k];
      map.set(row[k], (map.get(row[k]) || 0) + (k === "segment" ? row.orders : row.cents));
    }
  }
  const months = [...sums.month.keys()].sort();
  $("period").textContent = !months.length ? "No matching sales" :
    months.length === 1 ? months[0] : months[0] + " – " + months.at(-1);
  $("metrics").replaceChildren();
  for (const [label,value] of [["Net revenue",riel(cents)],["Orders",number.format(orders)],
    ["Units sold",number.format(units)],["Average order value",orders ? riel(cents/orders) : "—"]]) {
    const metric = el("div",undefined,"metric");
    metric.append(el("small",label),el("strong",value)); $("metrics").append(metric);
  }
  drawCharts();
}
function layoutChanged() {
  try {localStorage.setItem(storageKey,JSON.stringify({order,visible:[...visible]}));} catch {}
  drawCharts();
}
function move(from,to) {
  if (!keys.includes(from) || !keys.includes(to) || from === to) return;
  const target = order.indexOf(to);
  order.splice(order.indexOf(from),1); order.splice(target,0,from); layoutChanged();
  document.getElementById("move-" + from)?.focus();
}
function trend(data) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 480 178"); svg.setAttribute("role","img");
  svg.setAttribute("aria-label","Monthly net revenue in Cambodian riel. Exact values follow in the table.");
  function part(tag,attrs,text) {
    const n = document.createElementNS(svg.namespaceURI,tag);
    for (const [k,v] of Object.entries(attrs)) n.setAttribute(k,v);
    if (text !== undefined) n.textContent=text;
    svg.append(n); return n;
  }
  const max = Math.max(1,...data.map(v=>v[1]));
  const time = label => Number(label.slice(0,4))*12 + Number(label.slice(5));
  const first=time(data[0][0]), last=time(data.at(-1)[0]);
  const x = label => first===last ? 261 : 66+390*(time(label)-first)/(last-first);
  const y = value => 140-117*value/max;
  for (const ratio of [0,0.5,1]) {
    const pos=y(max*ratio);
    part("line",{x1:66,x2:456,y1:pos,y2:pos,stroke:"#dde7e5"});
    part("text",{x:60,y:pos+4,"text-anchor":"end"},number.format(Math.round(max*ratio/100)));
  }
  part("polyline",{points:data.map(([name,v])=>x(name)+","+y(v)).join(" "),fill:"none",stroke:"#087f72","stroke-width":3});
  data.forEach(([name,value],i) => {
    const dot=part("circle",{cx:x(name),cy:y(value),r:4,fill:"#087f72"});
    const tip=document.createElementNS(svg.namespaceURI,"title");tip.textContent=name+" · "+riel(value);dot.append(tip);
    if (i===0 || i===data.length-1 || (data.length<=5 && last-first<=5))
      part("text",{x:x(name),y:167,"text-anchor":"middle"},name);
  });
  const wrap=el("div"), details=el("details"), table=el("table"), head=table.createTHead().insertRow();
  for(const t of ["Month","Revenue (KHR)"])head.append(el("th",t));
  const body=table.createTBody();
  for(const [name,value] of data){const row=body.insertRow();row.append(el("td",name),el("td",riel(value)));}
  details.append(el("summary","View monthly figures"),table);wrap.append(svg,details);return wrap;
}
function bars(data,isCount) {
  const wrap=el("div",undefined,"bars"), max=data[0][1] || 1;
  for (const [label,value] of data) {
    const row=el("div",undefined,"barrow"), caption=el("div",undefined,"barlabel");
    caption.append(el("span",label),el("strong",isCount ? number.format(value) : riel(value)));
    const track=el("div",undefined,"track"), fill=el("span",undefined,"fill");
    fill.style.width=100*value/max+"%";track.append(fill);row.append(caption,track);wrap.append(row);
  } return wrap;
}
function drawCharts() {
  const shown=order.filter(k=>visible.has(k)), fragment=document.createDocumentFragment();
  $("empty").hidden=!!shown.length;
  shown.forEach((key,index)=>{
    const card=el("article"), head=el("div",undefined,"cardhead"), tools=el("div",undefined,"tools");
    card.dataset.chart=key;
    for (const [step,symbol] of [[-1,"←"],[1,"→"]]) {
      const button=el("button",symbol);button.disabled=!shown[index+step];
      button.title="Move "+charts[key]+(step<0?" earlier":" later");
      button.setAttribute("aria-label",button.title);
      button.onclick=()=>move(key,shown[index+step]);tools.append(button);
    }
    const grip=el("span","⠿","grip");grip.draggable=true;grip.id="move-"+key;grip.tabIndex=-1;
    grip.title="Drag to reorder";grip.ondragstart=e=>{
      dragged=key;e.dataTransfer.setData("text/plain",key);e.dataTransfer.effectAllowed="move";
    };
    grip.ondragend=()=>{dragged=null;document.querySelectorAll(".over").forEach(n=>n.classList.remove("over"));};
    card.ondragover=e=>{if(dragged && dragged!==key){e.preventDefault();card.classList.add("over");}};
    card.ondragleave=()=>card.classList.remove("over");
    card.ondrop=e=>{if(dragged){e.preventDefault();move(dragged,key);dragged=null;}};
    tools.append(grip);head.append(el("h3",charts[key]),tools);card.append(head);
    const data=[...sums[key]].sort((a,b)=>key==="month"?a[0].localeCompare(b[0]):b[1]-a[1]||a[0].localeCompare(b[0]));
    card.append(!data.length?el("p","No sales match these filters."):key==="month"?trend(data):bars(data,key==="segment"));
    fragment.append(card);
  });$("charts").replaceChildren(fragment);
}
refresh();
