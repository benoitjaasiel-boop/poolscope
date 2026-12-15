"use strict";
const $=id=>document.getElementById(id);
const mobile=()=>innerWidth<=740;
let data, current, selected, replay=false, last="original-0", epoch=0, ticker, failed=false;
const date=iso=>new Date(iso).toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
const h=iso=>new Date(iso).toISOString().slice(11,16);
const at=(r,k)=>new Date(Date.parse(data.windows[r.window][0])+k*3600000);
const span=(r,k,len)=>date(at(r,k))+" · "+h(at(r,k))+"–"+(date(at(r,k))===date(at(r,k+len))?"":date(at(r,k+len))+" ")+h(at(r,k+len))+" UTC";
const wd=id=>{const [a,b]=data.windows[id];return date(a)+" "+h(a)+" – "+date(b)+" "+h(b)+" UTC"};
const fmt=x=>x==null?"—":x<.01?"<0.01×":x.toFixed(2)+"×";
const leader=(r,side)=>side>0?r.a:side<0?r.b:"Tie";
const bestTitle=r=>r.state==="insufficient"?"Insufficient evidence":r.state==="holds"?"No reversal":r.best.length===1?"One hour flips the lead.":r.best.length+" hours flip the lead.";
const bucket=state=>({reversal:"Reversal",holds:"No reversal",insufficient:"Insufficient"})[state];
const ask=async api=>{const res=await fetch("/api/"+api,{cache:"no-store"});if(!res.ok)throw Error();return res.json()};
const table=(labels,rows,cls="")=>'<div class="tbl '+cls+'"><table><thead><tr>'+labels.map(l=>'<th>'+l+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const credit=()=>data.mode==="snapshot"?"GeckoTerminal v2 · Keyless snapshot":data.mode==="keyless"?"GeckoTerminal v2 · Keyless":"CoinGecko Onchain · Pro endpoint";
const switcher=(list,id)=>'<div class="switch">'+list.map(([target,title])=>'<a aria-current="'+(id===target)+'" href="#'+target+'">'+title+'</a>').join("")+'</div>';
const examples=id=>switcher([["original-1","RUMORS / LIANG"],["original-0","STONK / LIANG"]],id);
// The File is a tab-only record. No URL, filesystem, upload or download.
let saved=null;
function receipt(r){
 return {design:data.lock,id:r.id,pair:[r.a,r.b],window:r.window,outcome:r.state,tests:r.tests,
   reversals:r.tests?r.flips:null,cut:r.best?[r.best.start,r.best.length]:null};
}
function editClaim(){
 const has=saved&&current&&saved.id===current.id;
 $("load").disabled=!has;
 $("edit").hidden=!has||!saved.tests;
 if(has)$("countEdit").value=saved.reversals??"";
}
function announcement(){
 const n=$("notice"), loading=data.phase==="loading";
 const rolling=data.mode==="analyst"&&data.refresh;
 n.className=loading?"":"warn";n.hidden=data.phase==="complete";
 const checked=data.updated.slice(0,19).replace('T',' ')+" UTC";
 if(loading&&data.notice==="HTTP 429")n.textContent="Rate limit reached. Paused before one retry. Completed comparisons are available.";
 else if(loading)n.textContent=data.loaded+" of 14 pools checked · "+(data.mode!=="keyless"?"Checking fixed cases.":data.loaded<2?"Checking the two featured pairs first.":"Public API · more results arriving.");
 else if(data.phase!=="complete")n.textContent=(data.phase==="expired"?(rolling?"Historical check expired. Waiting for a verified result.":"Session expired. Restart the local service."):data.notice+" · "+data.loaded+" of 14 histories fetched. "+(data.notice==="HTTP 429"?"Rate limited. Collection stopped. Wait before restarting. ":"")+"No fallback data. See Method for outcomes.");
 if(rolling&&data.phase==="complete"&&["checking","delayed","blocked"].includes(data.refresh)){
   n.hidden=false;n.className=data.refresh==="checking"?"":"warn";
   n.textContent=(data.refresh==="checking"?"Rechecking historical results. ":"Refresh incomplete. ")+"Showing the last complete check from "+checked+".";
 }
 if(data.refresh==="fixed")$("source").firstElementChild.innerHTML="<strong>Solana</strong> · "+(data.mode==="snapshot"?"Saved study":"Fixed study")+" · Dec 8–12, 2026 UTC";
 $("stamp").textContent=credit()+" · "+(data.mode==="snapshot"?"Collected ":loading?"Started ":"Checked ")+(loading?data.started:data.updated).slice(0,19).replace('T',' ')+" UTC";
}
function waitView(){
 const loading=data.phase==="loading";
 $("view").innerHTML='<div class="loader"><h1>'+(loading?"Checking both pools…":"This comparison is unavailable.")+'</h1><p>'+(loading?"We need the creation times and both hourly histories before we can test a lead. You can read the method while the server works.":"The source check could not finish. The method page lists the request outcomes.")+'</p>'+(loading?'<progress max="14" value="'+data.loaded+'" aria-label="Pools checked"></progress>':'')+'<p><a href="#method">How the test works →</a></p></div>';
}
function draw(){
 const r=current;if(!r?.best||!$("chart"))return;
 const m=mobile(), W=m?342:1050,H=m?213:240,X=m?72:225,Y=m?267:824,mid=m?111:126;
 const d=r.share-50,e=r.best.afterShare-50;
 const extent=Math.max(.1,Math.abs(d),Math.abs(e)),amp=m?29:47;
 const a=mid-d/extent*amp,b=mid-e/extent*amp;
 const color=x=>x>0?"#2155d9":x<0?"#b54812":"#50627a";
 const tx=(x,y,word,size,c,wt=600,anchor="middle")=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'" text-anchor="'+anchor+'" fill="'+c+'" font-weight="'+wt+'">'+word+'</text>';
 const cap=(x,y,side,value,first)=>{
  const below=side<0, c=color(side), align=first?"end":"start";
  const pos=x+(first?-20:20), yy=below?y+(m?25:31):y-(m?13:15);
  if(m)return tx(x,yy,value.toFixed(2)+"%",22,c,720)+tx(x,below?yy+19:yy-24,leader(r,side)+(side?" leads":""),13.5,c);
  return tx(pos,y-2,value.toFixed(2)+"%",34,c,720,align)+tx(pos,y+24,leader(r,side)+(side?" leads":""),17,c,600,align)
 };
 const label1=m?"Matched · "+r.matched+"h":"Matched hours · "+r.matched+"h";
 const label2=(replay?"Remaining":"If removed")+" · "+(r.matched-r.best.length)+"h";
 const point=(x,y,c,on)=>'<circle cx="'+x+'" cy="'+y+'" r="'+(on?15:10)+'" fill="'+c+'" opacity=".14"/><circle cx="'+x+'" cy="'+y+'" r="'+(on?8:6)+'" fill="'+c+'" stroke="white" stroke-width="2"/>';
 const c1=color(r.side),c2=color(r.best.afterSide);
 const t0=Math.max(.02,Math.min(.98,d/(d-e)||.5));
 const mask='<defs><linearGradient id="trace"><stop offset="'+t0+'" stop-color="'+c1+'"/><stop offset="'+t0+'" stop-color="'+c2+'"/></linearGradient></defs>';
 const dot=first=>'<line x1="'+first+'" x2="'+first+'" y1="30" y2="'+(H-8)+'" stroke="#dae3ef" stroke-dasharray="3 5"/>';
 const isFlat=r.share===r.best.afterShare;
 const txt=r.a+" share of combined volume changes from "+r.share+"% to "+r.best.afterShare+"%.";
 $("chart").innerHTML='<svg class="chart" role="img" aria-label="'+txt+'" viewBox="0 0 '+W+' '+H+'">'+mask+
 '<rect x="0" y="29" width="'+W+'" height="'+(mid-29)+'" rx="5" fill="#f2f6ff"/><rect x="0" y="'+mid+'" width="'+W+'" height="'+(H-mid-6)+'" rx="5" fill="#fff7ef"/>'+
 dot(X)+dot(Y)+'<line x1="0" y1="'+mid+'" x2="'+W+'" y2="'+mid+'" stroke="#667994" stroke-dasharray="5 5"/>'+
 tx(X,18,label1,m?13:16,"#50627a")+tx(Y,18,label2,m?13:16,"#50627a")+
 '<line x1="'+X+'" x2="'+Y+'" y1="'+a+'" y2="'+b+'" pathLength="1" stroke="'+(isFlat?c1:"url(#trace)")+'" stroke-width="'+(m?4:5)+'" stroke-linecap="round" '+(replay?'class="trace"':'stroke-dasharray=".017 .014"')+'/>'+
 point(X,a,c1,!replay)+'<g '+(replay?'class="point"':'')+'>'+point(Y,b,c2,replay)+'</g>'+
 cap(X,a,r.side,r.share,true)+cap(Y,b,r.best.afterSide,r.best.afterShare,false)+
 '<rect x="'+(m?0:6)+'" y="'+(mid-12)+'" width="'+(m?46:53)+'" height="24" rx="6" fill="#fff" stroke="#cbd6e8"/>'+
 tx(m?23:32,mid+5,"50%",m?12:15,"#415a78")+'</svg>';
}
function lead(){
 const r=current,t=r.best,after=leader(r,t.afterSide);
 const flipped=t.afterSide*r.side<0;
 $("title").textContent=!replay?bestTitle(r)+(r.state==="holds"?" in "+r.tests+" tests.":""):!t.afterSide?"The pools tie.":after+(flipped?" takes the lead.":" stays ahead.");
 $("deck").innerHTML=(replay?"Removed ":"Try removing ")+ '<strong>'+span(r,t.start,t.length)+'</strong> from both pools.'+(replay?" "+(r.matched-t.length)+" matched hours remain.":"");
 $("go").textContent=replay?"Restore "+(t.length===1?"hour":"interval"):flipped?"Replay the flip":"Run strongest test";
 $("go").setAttribute("aria-pressed",replay);
 $("summary").innerHTML="Matched ratio <b>"+fmt(r.matchedRatio)+"</b> → "+(replay?"remaining":"if removed")+" <b>"+fmt(t.afterRatio)+'</b> <a href="#numbers" id="math">Check the numbers ↓</a>';
 $("math").onclick=ev=>{ev.preventDefault();$("numbers").scrollIntoView()};
 draw();
}
function heat(){
 const r=current,rows=r.grid;
 const names={H:"Same leader",F:"Lead flips",T:"Tie",X:"Excluded"};
 function cell(k,len,kind){
  const state=rows[len-1][k-r.first]||"X";
  const name=names[state]+" · "+span(r,k,len);
  return '<button class="'+kind+' '+state+'" data-start="'+k+'" data-len="'+len+'" title="'+name+'" aria-label="'+name+'" tabindex="-1" '+(state==="X"?"disabled":"")+'>'+(state==="F"?"↔":state==="T"?"=":"")+'</button>';
 }
 const times=Array.from({length:24},(_,i)=>i);
 const ticks=times.map(k=>'<span>'+(k%3===0?h(at(r,k)).slice(0,2):"")+'</span>').join("");
 $("strip").innerHTML=times.map(k=>cell(k,1,"bin")).join("");
 $("ticks").innerHTML=ticks;
 $("map").innerHTML='<span>UTC</span>'+ticks+rows.map((row,i)=>'<span>'+(i+1)+'h</span>'+times.map(k=>cell(k,i+1,"cell")).join('')).join("");
 for(const btn of document.querySelectorAll("[data-start]")){
  const k=+btn.dataset.start,len=+btn.dataset.len;
  btn.onclick=()=>{select(k,len);if(btn.classList.contains('bin'))$("answer").scrollIntoView({block:"center"})};
  btn.onkeydown=ev=>{
    if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(ev.key))return;
    ev.preventDefault();
    const dy=btn.classList.contains("bin")?0:ev.key==="ArrowDown"?1:ev.key==="ArrowUp"?-1:0;
    const dx=ev.key==="ArrowRight"?1:ev.key==="ArrowLeft"?-1:0;
    select(k+dx,len+dy);
    document.querySelector("."+(btn.classList.contains("bin")?"bin":"cell")+".on")?.focus();
  };
 }
 const options=(n,fn)=>Array.from({length:n},(_,i)=>'<option value="'+fn(i)[0]+'">'+fn(i)[1]+'</option>').join("");
 $("length").innerHTML=options(rows.length,i=>[i+1,(i+1)+"h"]);
 $("length").onchange=()=>select(selected.start,+$("length").value);
 $("start").onchange=()=>select(+$("start").value,selected.len);
 $("prev").onclick=()=>select(selected.start-1,selected.len);
 $("next").onclick=()=>select(selected.start+1,selected.len);
 $("reset").onclick=()=>select(r.best.start,r.best.length);
 select(r.best.start,r.best.length);
}
function select(k,len){
 const r=current;
 len=Math.min(r.grid.length,Math.max(len,1));
 const row=r.grid[len-1], max=r.first+row.length-1;
 k=Math.min(Math.max(r.first,k),max);selected={start:k,len};
 $("start").innerHTML=[...row].map((_,i)=>'<option value="'+(i+r.first)+'">'+date(at(r,i+r.first))+' · '+h(at(r,i+r.first))+'</option>').join('');
 $("start").value=k;$("length").value=len;$("prev").disabled=k===r.first;$("next").disabled=k===max;
 const flag=row[k-r.first];
 $("answer").innerHTML=span(r,k,len)+" removed · <b>"+(flag==="T"?"Tie":leader(r,r.side*(flag==="F"?-1:1))+(flag==="F"?" takes the lead":" stays ahead"))+'</b>';
 for(const btn of document.querySelectorAll("[data-start]")){
   const strip=btn.classList.contains("bin");
   const on=+btn.dataset.start===k&&(strip||+btn.dataset.len===len);
   btn.classList.toggle("on",on);btn.setAttribute("aria-pressed",on);btn.tabIndex=on?0:-1;
 }
}
function board(r){
 current=r;last=r.id;replay=false;$("story").href="#"+r.id;
 const top='<div class="row choices">'+examples(r.id)+'<small>'+wd(r.window)+'</small></div>';
 const names=r.a+" / "+r.b;
 const more='<p><a href="#pairs">All pairs&nbsp;→</a>　<a href="#later">Fixed follow-up&nbsp;→</a></p>';
 if(!r.best){
   $("view").innerHTML='<div class="hero"><h1 id="title">Insufficient evidence.</h1><p>'+names+' · '+wd(r.window)+'</p></div><div class="panel"><h2>'+r.reason+'</h2><p>'+(r.matched==null?"A required request could not be used.":r.matched+" of "+r.eligible+" shared full hours matched.")+' No intervals were tested. Unknown volume is never filled with zero.</p><p>This comparison gives no verdict on whether the lead would hold.</p>'+more+'</div><div class="sub">'+top+'</div>';return;
 }
 const key='<div class="legend"><span><i class="key F">↔</i>Reversal</span><span><i class="key"></i>Same lead</span>'+(r.grid.join("").includes("T")?'<span>= Tie</span>':'')+'</div>';
 const score=r.flips+" of "+r.tests+" intervals reversed the lead.";
 $("view").innerHTML='<div class="row hero"><div><h1 id="title"></h1><p id="deck"></p></div><button class="solid" id="go"></button></div>'+
 '<section class="panel board">'+top+'<div class="plot"><div class="row"><h3>'+r.a+' share of combined volume</h3><small>50% = tie</small></div><figure id="chart"></figure></div><div class="summary" id="summary"></div>'+
 '<div class="lane"><div class="row"><strong>Single-hour reversals · '+r.single+' of '+r.matched+'</strong>'+key+'</div><div class="bins" id="strip"></div><div class="hourlabels" id="ticks"></div><p class="note">Each column removes one matched hour. Starts in UTC.'+(r.first?' Stripes mark excluded hours.':'')+'</p></div></section>'+
 '<section class="sub" id="numbers"><h2>Check the numbers</h2>'+
 table(["USD volume","Hours",r.a+" / "+r.b,"Leader"],[["Full window","24h",fmt(r.fullRatio),r.fullRatio==null?"Unknown":r.fullRatio===1?"≈ 1.00×":r.fullRatio>1?r.a:r.b],["Matched",r.matched+"h",fmt(r.matchedRatio),leader(r,r.side)],["Recommended cut",(r.matched-r.best.length)+"h left",fmt(r.best.afterRatio),leader(r,r.best.afterSide)]],"totals")+
 '<p>'+(r.partial.some(Boolean)?(r.partial[0]?r.a:r.b)+' opened during the window. The partial launch hour counts only toward the full window. ':"")+(r.retained.every(x=>x!=null)?"Matching retains <b>"+r.retained[0]+"%</b> of "+r.a+" and <b>"+r.retained[1]+"%</b> of "+r.b+" volume. ":"A full ratio needs all expected hours. ")+'Shares and ratios are rounded after testing.</p></section>'+
 '<section class="sub"><div class="testhead"><h2>Try a different interval</h2>'+key+'</div><p><strong>'+score+'</strong> A column chooses the start, a row chooses the duration. Overlapping tests reuse hours. These counts are not probabilities.</p><div class="panel sub"><div id="map" class="map"></div><div class="controls"><label>Start (UTC)<select id="start"></select></label><label>Length<select id="length"></select></label><button id="prev" aria-label="Previous start">←</button><button id="next" aria-label="Next start">→</button><button id="reset">Recommended</button></div><div id="answer" role="status"></div></div></section>'+
 '<section class="sub"><h2>How much evidence is enough?</h2><p>Both pools must trade in every shared full hour. Each test retains at least half of the matches. A tie cannot reverse a lead. The chart uses the shortest reversal or the most adverse cut if the lead holds.</p>'+more+'</section>';
 $("go").onclick=()=>{replay=!replay;lead();select(r.best.start,r.best.length)};
 lead();heat();
}
function list(rows){
 if(!rows.length)return "<p>No pairs match this filter yet.</p>";
 return table(["Pool A / B","Matched","Full A/B","Matched A/B","Shortest flip"],rows.map(r=>[
 '<a href="#'+r.id+'">'+r.a+' / '+r.b+'</a>',r.matched==null?"—":r.matched+" / "+r.eligible,fmt(r.fullRatio),fmt(r.matchedRatio),
 r.state==="reversal"?'<span class="blue">'+r.length+'h ↔</span>':r.state==="holds"?"None":"Insufficient"]),"pairs");
}
function pairs(){
 let win="original";
 $("view").innerHTML='<h1>All pairs</h1><p id="count"></p><div class="find"><select aria-label="Study window" id="window"><option value="original">Dec 8–9</option><option value="later">Dec 11</option></select><select id="filter" aria-label="Filter by result"><option value="all">All results</option><option value="reversal">Reversal</option><option value="one">One hour</option><option value="holds">No reversal</option><option value="insufficient">Insufficient</option></select><input id="search" type="search" placeholder="Pool name or address" aria-label="Pool name or address"></div><div id="rows"></div>';
 function filter(){
   win=$("window").value;
   const q=$("search").value.trim().toLowerCase(), flag=$("filter").value;
   const all=data.rows.filter(r=>r.window===win), count=s=>all.filter(r=>r.state===s).length;
   $("count").textContent=all.length+" of 91 pairs · "+count("reversal")+" with a reversal · "+count("holds")+" without · "+count("insufficient")+" insufficient. "+wd(win);
   $("rows").innerHTML=list(all.filter(r=>(flag==="all"||flag===r.state||flag==="one"&&r.single)&&[r.a,r.b].some(x=>(x+" "+data.pools[x]).toLowerCase().includes(q))));
 }
 $("window").onchange=$("filter").onchange=$("search").oninput=filter;filter();
}
function follow(){
 const rows=data.rows.filter(r=>r.fixed), usable=rows.filter(r=>r.state!=="insufficient");
 $("view").innerHTML='<h1>Does it happen again?</h1><p>Dec 11, 2026 · 00:00 to 24:00 UTC. Same 14 Solana pools, a later day. Seven disjoint pairs were fixed before data collection.</p><div class="panel sub"><h2 id="fixed">'+(rows.length!==7?rows.length+" of 7 checked":usable.length?usable.filter(r=>r.single).length+" of "+usable.length+" eligible pairs had a one-hour reversal.":"No eligible comparisons.")+'</h2><p>Of 7 fixed pairs, '+(rows.length-usable.length)+' lacked sufficient evidence and '+(7-rows.length)+' are pending. A longer reversal does not count toward this question.</p></div>'+list(rows)+'<p>Pool addresses were sorted in ASCII order and paired with the next unused address. No replacements. Reusing pools on a different day limits generalization.</p><p><a href="#method">View the fixed design and request log →</a></p>';
}
function method(){
 $("view").innerHTML='<article><h1>Method & sources</h1><p>'+credit()+' · Solana DEX pool creation times and positive hourly USD volume. Fixed addresses identify pools. '+(data.mode==="snapshot"?"This saved study replays comparisons calculated on "+data.updated.slice(0,19).replace("T"," ")+" UTC. It makes no live market requests. Run the keyless source locally for a new calculation.":"The server requests these histories directly and keeps source observations in working memory only during calculation.")+'</p>'+
 '<h2>Two definitions of volume</h2><p>A full-window ratio needs every expected observation while each pool existed, including its partial opening hour. A match needs both pools to have existed for the entire UTC hour with valid positive volume on both sides. No swaps reported, invalid candles, absent histories and failed responses stay unknown.</p>'+
 '<h2>What would change the leader?</h2><p>Compare matched sums for A and B. Remove each consecutive block from both, retaining at least half of the matched hours. Only a strict change of sign counts. A missing shared hour, fewer than two matches, or a starting tie stops the search.</p><p>Prefer the shortest reversal, then the strongest swing against the leader, then the earliest. Without a reversal show the most adverse allowed cut. Every result is checked by summing retained rows again. The share chart shows A divided by the two pools’ combined matched volume. Its vertical scale fits each case around 50%.</p>'+
 '<h2>Study design</h2><p>2026 · '+wd("original")+' and '+wd("later")+'. End times are exclusive. The first two examples were chosen after inspection. The later panel reuses this cohort, with seven pairs fixed before collection. All other pairings are exploratory.</p><p>Local design time '+data.locked.slice(0,19).replace("T"," ")+' UTC. SHA-256 of study.json</p><code>'+data.lock+'</code>'+
 '<h2>'+(data.mode==="snapshot"?"Original collection":"Source requests")+'</h2><p>Pool metadata in one batch, then one fixed OHLCV history per available pool. No source export or trading recommendation. Claims stay in this tab. Checks compare test counts with the same calculation. Only derived comparisons are shown.</p>'+
 table(["Request","UTC start","Outcome"],data.calls.map(c=>[c.item,c.start.slice(5,19).replace("T"," "),c.status]))+
 '<details><summary>14 Solana pool addresses</summary>'+Object.entries(data.pools).map(([n,a])=>'<p><a target="_blank" rel="noreferrer" href="https://www.geckoterminal.com/solana/pools/'+a+'">'+n+' ↗</a><br><code>'+a+'</code></p>').join("")+'</details></article>';
}
function unavailable(){
 ++epoch;if($("dialog").open)$("dialog").close();
 failed=true;current=null;$("receipt").disabled=true;$("notice").hidden=true;
 $("view").innerHTML='<div class="loader"><h1>Server unavailable.</h1><p>The study could not be reached. Reconnect and try again.</p><p><button id="again">Try again</button></p></div>';
 $("again").onclick=()=>location.reload();
}
async function route(keep=false){
 const seq=++epoch, page=location.hash.slice(1)||"original-0";
 current=null;$("receipt").disabled=true;
 const main=["pairs","method","later"].includes(page)?page:"story";
 for(const a of document.querySelectorAll("nav a"))a.setAttribute("aria-current",a.id===main||a.hash==="#"+main?"page":"false");
 if(!keep)window.scrollTo(0,0);
 if(page==="pairs")return pairs();
 if(page==="method")return method();
 if(page==="later")return follow();
 if(!data.rows.some(r=>r.id===page)){
    if(data.phase==="loading"||data.phase==="expired"||data.phase==="failed")return waitView();
    location.hash="original-0";return;
 }
 try{
   const r=await ask("test/"+page);
   if(seq!==epoch)return;
   board(r);$("receipt").disabled=false;
 }catch{unavailable()}
}
function same(a,b){
 if(a===b)return true;
 if(!a||!b||typeof a!=="object"||typeof b!=="object"||Array.isArray(a)!==Array.isArray(b))return false;
 return Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>Object.hasOwn(b,k)&&same(a[k],b[k]));
}
$("receipt").disabled=true;
$("receipt").onclick=()=>{
 if(!current)return;
 $("feedback").textContent="";$("feedback").className="";
 $("filecase").textContent=current.a+" / "+current.b+" · "+wd(current.window);editClaim();$("dialog").showModal();
};
$("close").onclick=()=>$("dialog").close();
$("save").onclick=()=>{
 if(!current)return;
 const claim=receipt(current);
 saved={...claim,file:new File([JSON.stringify(claim)],"claim.json",{type:"application/json"})};editClaim();
 $("feedback").className="";$("feedback").textContent="Saved in this tab. Check the count or change it to test a copy.";
};
$("countEdit").oninput=()=>{$("feedback").textContent=""};
$("load").onclick=async()=>{
 if(!current||!saved||saved.id!==current.id)return;
 const msg=$("feedback"),run=data.started,previous=saved;
 const copy=JSON.parse(await previous.file.text());
 if(saved!==previous||current?.id!==copy.id)return;
 if(copy.tests){
   if(!/^\d{1,6}$/.test($("countEdit").value)){
     msg.className="fail";msg.textContent="Enter a whole number.";return;
   }
   copy.reversals=Number($("countEdit").value);
 }
 try{
   const r=await ask("test/"+copy.id);
   if(run!==data.started||current?.id!==copy.id)return;
   if(!same(receipt(r),copy)){
     msg.className="fail";msg.textContent="Claim rejected. The count differs from this calculation. The current view is unchanged.";return;
   }
   msg.className="";msg.textContent="Claim matches · "+r.a+" / "+r.b+" · "+(r.tests?r.tests+" tests · "+r.flips+" reversals.":"Insufficient evidence · 0 tests. No verdict.");
 }catch{msg.className="fail";msg.textContent="Server unavailable. The claim was not checked."}
};
let refreshing=false;
async function refresh(){
 if(refreshing)return;
 refreshing=true;clearTimeout(ticker);
 let delay=15000;
 try{
   const status=await ask(data?"status":"study");
   if(failed||!data||status.started!==data.started||status.updated!==data.updated||status.phase!==data.phase||status.refresh!==data.refresh){
     const init=!data,wasFailed=failed,oldRun=data?.started;
     data=init?status:await ask("study");failed=false;announcement();
     const changed=oldRun!==data.started, ended=["expired","failed"].includes(data.phase);
     if(changed||ended){saved=null;if($("dialog").open)$("dialog").close()}
     if(changed||wasFailed||!current||ended){
       const state=["search","filter","window"].map(id=>$(id)?.value);
       const old=current,wasReplay=replay;
       await route(!init);
       if(changed&&old&&wasReplay&&same(old,current)&&$("go"))$("go").click();
       if($("search")&&state[0]!==undefined){
         ["search","filter","window"].forEach((id,i)=>$(id).value=state[i]);$("search").oninput();
       }
     }
   }
   if(!failed&&data.phase==="loading")delay=data.loaded<3&&Date.now()-Date.parse(data.started)<12000?220:1800;
   else if(!failed&&data.refresh==="fixed")delay=null;
   else if(!failed&&data.mode==="analyst"&&data.refresh){
     delay=data.refresh==="checking"?3000:60000;
     if(status.expiresIn>0)delay=Math.min(delay,status.expiresIn*1000);
     else if(data.phase!=="expired")delay=1000;
   }else if(!failed&&data.phase!=="expired")delay=Math.max(1000,Date.parse(data.started)+21600000-Date.now()+1000);
   else if(!failed)delay=null;
 }catch{unavailable()}
 finally{refreshing=false;if(delay!==null)ticker=setTimeout(refresh,delay)}
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
window.onhashchange=()=>{if(data&&!failed)route()};
window.onresize=()=>draw();refresh();
