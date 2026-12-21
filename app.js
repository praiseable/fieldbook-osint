"use strict";
const el = id => document.getElementById(id);
const phone = el("tel");
const iti = intlTelInput(phone, {initialCountry:"pk",validationNumberTypes:null,formatAsYouType:false});
const clearOutput = () => el("result").textContent = "Choose a country or include the international prefix.";
phone.addEventListener("input",clearOutput);
phone.addEventListener("countrychange",clearOutput);
el("check").onreset = () => { iti.setNumber(""); clearOutput(); };
el("check").onsubmit = event => {
  event.preventDefault();
  const raw = phone.value.trim();
  if (!/^\+?[0-9 ().-]+$/.test(raw) || !iti.isValidNumberPrecise()) {
    el("result").textContent = "Invalid number. Check the country and digits. Leave out extensions.";
    return;
  }
  const e164 = iti.getNumber();
  el("result").textContent = /^\+[1-9]\d{1,14}$/.test(e164)
    ? "Valid format   ·   E.164   "+e164+"   ·   "+iti.getNumber(intlTelInput.utils.numberFormat.INTERNATIONAL)
    : "Outside the supported E.164 length.";
};
const files = typeof audit === "undefined" ? [] : audit.files;
const sum = key => files.reduce((n,x)=>n+x[key],0);
el("totals").textContent = files.length+" files   /   "+sum("forms")+" forms   /   "+sum("opens")+" window.open references";
function render(){
  const q = el("query").value.toLowerCase().trim(), category = el("group").value;
  const matches = files.filter(x => (category==="All files" || x.group===category) &&
    (x.path.toLowerCase().includes(q)||x.sha256.includes(q)));
  el("matches").textContent = matches.length+" of "+files.length+" files";
  el("rows").replaceChildren();
  for(const x of matches){
    const tr = el("rows").insertRow(), details = document.createElement("details");
    const summary = document.createElement("summary"), code = document.createElement("code");
    summary.textContent=x.path;
    code.textContent=x.size+" bytes · SHA-256 "+x.sha256;
    details.append(summary,code);
    tr.insertCell().append(details);
    for(const k of ["forms","opens","scripts","frames"]) tr.insertCell().textContent=x[k];
  }
}
el("query").oninput=el("group").onchange=render;
render();
for(const id of ["library","design"]) el(id).onclick = () => {
  el("catalog").hidden=id==="design";
  el("plan").hidden=id==="library";
  for(const key of ["library","design"]) el(key).setAttribute("aria-pressed",String(key===id));
};
if(location.hash==="#plan") el("design").click();
