let graph={nodes:[],edges:[]};
function loadGraph(data){
 graph=data;
 $("findNode").value="";
 filterGraph();
}
function filterGraph(){
 const q=$("findNode").value.toLowerCase();
 const nodes=graph.nodes.filter(n=>(n.label+" "+n.kind).toLowerCase().includes(q));
 const select=$("focus"),table=$("nodes");
 select.replaceChildren();table.replaceChildren();
 for(const n of nodes){
   select.add(new Option(n.kind+" · "+n.label.slice(0,100),n.id));
   const row=table.insertRow();row.insertCell().textContent=n.kind;
   add(row.insertCell(),"button",n.label).onclick=()=>focusNode(n.id);
   row.insertCell().textContent=n.records.map(i=>"#"+i).join(", ");
 }
 draw();
}
function focusNode(id){
 if(!Array.from($("focus").options).some(o=>o.value===id)){
   $("findNode").value="";filterGraph();
 }
 $("focus").value=id;draw();
}
function draw(){
 const id=$("focus").value, root=$("map"),side=$("detail");
 root.replaceChildren();side.replaceChildren();
 const all=new Map(graph.nodes.map(n=>[n.id,n]));
 const n=all.get(id);
 if(!n){add(side,"p",graph.nodes.length?"No matching entities.":"Save a record to build your case graph.");return}
 const neighbors=graph.edges.filter(e=>e.subject===id||e.target===id);
 add(side,"small",n.kind.toUpperCase());add(side,"h3",n.label);
 for(const rid of n.records){
   add(side,"button","View record #"+rid).onclick=()=>{
     $("filter").value="";render();
     const rec=$("record-"+rid);if(rec){rec.querySelector("details").open=true;rec.scrollIntoView({behavior:"smooth",block:"center"})}
   };
 }
 add(side,"p",neighbors.length+" connections");
 function svg(parent,name,attrs){
   const el=document.createElementNS("http://www.w3.org/2000/svg",name);
   for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
   parent.append(el);return el;
 }
 const height=Math.max(210,80*Math.min(8,neighbors.length));
 const scene=svg(root,"svg",{viewBox:"0 0 650 "+height,"aria-label":"Relationships for "+n.label});
 function box(node,x,y,center=false){
   const g=svg(scene,"g",{role:"button",tabindex:0,"aria-label":node.label});
   svg(g,"title",{}).textContent=node.label;
   svg(g,"rect",{x,y:y-29,width:214,height:58,rx:10,fill:center?"#103e41":"white",stroke:"#9bbeb5"});
   for(const [dy,label] of [[-6,node.kind.toUpperCase()],[14,node.label.length>25?node.label.slice(0,24)+"…":node.label]]){
      svg(g,"text",{x:x+12,y:y+dy,fill:center?"white":"#16534e","font-size":dy<0?11:13}).textContent=label;
   }
   g.onclick=()=>focusNode(node.id);
   g.onkeydown=e=>{if(e.key==="Enter")g.onclick()};
 }
 neighbors.forEach((edge,i)=>{
   const other=all.get(edge.subject===id?edge.target:edge.subject);
   const label=edge.predicate.replaceAll("_"," ");
   add(side,"button",label+" · "+other.label+" ("+edge.records.map(r=>"#"+r).join(", ")+")").onclick=()=>focusNode(other.id);
   if(i>=8)return;
   const y=(i+.5)*height/Math.min(8,neighbors.length);
   svg(scene,"path",{d:"M226 "+height/2+" C300 "+height/2+" 248 "+y+" 425 "+y,stroke:"#619c96",fill:"none"});
   svg(scene,"text",{x:324,y:y-5,"font-size":12,fill:"#295c5d"}).textContent=label;
   box(other,425,y);
 });
 box(n,12,height/2,true);
 if(neighbors.length>8)add(root,"p","Showing 8 connections. All are listed alongside.");
}
