'use strict';
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const offline=location.protocol==='file:';
const date=s=>new Date(s).toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'});
let rows=[],selected=null,tab='Draft',follow=false,dirty=false,timer,busy=false,view='Overview',chosen=new Set();
let memory=offline?window.sample:[];
if(offline){try{memory=JSON.parse(localStorage.getItem('wardline-v3')||'null')||memory}catch{}}
const glyphs={
 Overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 Hospitals:'M2 21h20M5 21V4h14v17M12 7v5M9.5 9.5h5M10 21v-5h4v5',
 Outreach:'M3 5h18v14H3zM3 6l9 7 9-7',
 'Follow-ups':'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4M9 15l2 2 4-4',
 Assistant:'M10 3L8 10 2 12l6 2 2 7 2-7 6-2-6-2zM19 2v6M16 5h6M19 16v5M16.5 18.5h5',
 Export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5',
 plus:'M12 5v14M5 12h14',menu:'M3 6h18M3 12h18M3 18h18',
 target:'M20 12a8 8 0 1 1-8-8M16 12a4 4 0 1 1-4-4M12 12l9-9m-4 0v4h4',
 check:'M4 13l5 5L20 6',right:'M9 6l6 6-6 6',pin:'M19 10q0 5-7 11-7-6-7-11a7 7 0 0 1 14 0M14 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
};
const icon=(name,size=18)=>'<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+glyphs[name]+'"/></svg>';
const pages=['Overview','Hospitals','Outreach','Follow-ups','Assistant'];
const subtitles=['Your hospital pipeline and next steps.','Research, filter and compare hospital profiles.','Review personalized drafts before approval.','Review reminders four days after drafting.','Explore the evidence in your saved records.'];
const bind=(selector,fn)=>document.querySelectorAll(selector).forEach(fn);
const scope=()=>rows.filter(r=>!$('origin').value||r.origin===$('origin').value);
const byFit=(a,b)=>b.score-a.score||(b.facts.beds||0)-(a.facts.beds||0);
const dueNow=r=>Date.parse(r.due)<=Date.now();
function opportunity(r){
 if(r.draft_source==='Service-specific rules' && r.draft.subject.includes('| Reviewing ')){
  const topic=r.draft.subject.split('| Reviewing ')[1];if(topic)return topic[0].toUpperCase()+topic.slice(1);
 }
 const services=r.facts.services.join(' ').toLowerCase();
 for(const [match,label] of [[/transplant/,'Authorization timeline'],[/neurosurg|cardiac surgery/,'Implant reconciliation'],[/bariatric/,'Procedure authorization'],[/stroke|critical care/,'Discharge coordination'],[/arthroscop|joint replacement/,'Attachment checks'],[/oncol|cancer/,'Cycle approvals'],[/cardi|heart/,'Cardiac billing']]){
  if(match.test(services))return label;
 }
 return 'Claims documentation';
}
function landscape(){
 const windows=(x,y,w,h)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="url(#glass)"/>';
 return '<svg id="sky" viewBox="0 0 330 190" aria-hidden="true"><defs><pattern id="glass" width="14" height="14" patternUnits="userSpaceOnUse"><rect x="2" y="2" width="9" height="8" rx="1" fill="#638baf"/></pattern></defs>'+
 '<circle cx="222" cy="94" r="86" fill="#b6e5ef"/><circle cx="260" cy="43" r="21" fill="#fff3bf"/><path fill="#c1dce8" d="M0 168L30 132h38V99h27v23h20V76h44v50h85V80h24v33h14V56h26v75h22v59H0Z"/>'+
 '<path fill="#98bfd6" d="M83 165V86l28-15h80v96zm103-108 54 14v100h-54z"/><path fill="#f7fcff" d="M111 72h74v94h-74zm37-35h73v130h-73z"/><path fill="#86aeca" d="M221 37l25 18v113h-25z"/>'+
 '<path fill="#1d6384" d="M144 34h79v6h-79zm79 0 26 18v6l-26-18zM106 69h42v6h-42z"/><path fill="#109883" d="M180 46h9v25h-9zM172 54h25v9h-25z"/>'+
 windows(114,83,32,70)+windows(155,78,60,50)+windows(224,68,20,62)+
 '<path fill="#fcffff" d="M80 126h99v41H80zm117-20h85v61h-85z"/><path fill="#6c9dbc" d="M282 106l16 11v51h-16z"/>'+windows(84,129,67,26)+windows(210,111,64,40)+
 '<path fill="#255879" d="M154 135h53v34h-53z"/><path fill="#64bfd0" d="M161 139h16v29h-16zm20 0h16v29h-16z"/><path fill="#0b887f" d="M145 127h71v9h-71z"/>'+
 '<path fill="#9bd6c9" d="M0 187Q23 148 123 164T330 151v39H0Z"/><path d="M171 166h26l36 24h-88z" fill="#fcffff"/>'+
 [54,76,115,268,300,321].map((x,i)=>'<g transform="translate('+x+' '+(147+i%3*7)+')"><ellipse rx="12" ry="'+(i%2?15:23)+'" fill="'+(i%2?'#46ad91':'#148975')+'"/><path d="M0 20V-4m0 7 5-6" stroke="#25675f" stroke-width="2"/></g>').join('')+'</svg>';
}
function toast(text){
 ($('drawer').open?$('drawer'):$('research').open?$('research'):document.body).appendChild($('toast'));$('toast').textContent=text;$('toast').hidden=false;clearTimeout(timer);
 timer=setTimeout(()=>$('toast').hidden=true,4400);
}
async function api(path,data){
 const res=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});
 const result=await res.json();if(!res.ok)throw Error(result.error);return result;
}
function canLeave(){if(dirty&&!confirm('Discard unsaved changes?'))return false;dirty=false;return true}
function navigate(dest){
 view=dest;follow=view==='Follow-ups';chosen.clear();$('stage').value=view==='Outreach'?'Drafted':'';
 $('sort').value=follow?'due':'score';$('min').value='0';$('search').value='';
 document.body.classList.remove('open');draw();
}
function draw(){
 const subset=scope(), ranked=subset.slice().sort(byFit),pending=ranked.filter(r=>r.status==='Drafted');
 const home=view==='Overview',assistant=view==='Assistant';
 $('nav').innerHTML=pages.map((v,i)=>(i===0?'<div class="overline">Workspace</div>':i===4?'<div class="overline">Intelligence</div>':'')+
 '<button data-page="'+v+'" class="'+(v===view?'active':'')+'">'+icon(v)+v+(i===2?'<small>'+pending.length+'</small>':'')+'</button>').join('');
 $('crumb').innerHTML='Workspace <span>/</span> <b>'+view+'</b>';
 $('title').textContent=view==='Overview'?'Pipeline overview':view;
 $('subtitle').textContent=subtitles[pages.indexOf(view)];
 $('assistant').hidden=!assistant;$('board').hidden=assistant;$('metrics').hidden=!home;$('insights').hidden=!home;
 $('footer').textContent=(offline?'Offline preview · Sample edits stay in this browser. Run start.sh for live research.':'Local workspace · Approvals do not send emails.')+' Verify sources and recipients before outreach.';
 if(home){
  const high=ranked.filter(r=>r.score>=75).length,mid=ranked.filter(r=>r.score>=50&&r.score<75).length,low=ranked.length-high-mid;
  $('metrics').innerHTML=[['Hospitals',subset.length,'Hospitals'],['High fit',high,'target'],['Drafts to review',pending.length,'Outreach'],['Reviews due',ranked.filter(dueNow).length,'Follow-ups']].map(([name,n,g],i)=>
   '<button class="card stat" data-stat="'+i+'"><span class="tile">'+icon(g,21)+'</span><span>'+name+'<b>'+n+'</b></span></button>').join('');
  const top=pending[0];
  $('insights').innerHTML='<div class="focus card">'+landscape()+'<div class="focuscopy"><div class="overline">'+icon('Assistant',16)+' '+(top?'Next for review · '+top.origin:'Research queue')+'</div><h2>'+esc(top?top.hospital:'No pending drafts')+'</h2><p>'+esc(top?opportunity(top)+' · '+top.score+'/100 fit':'Start research to build your pipeline.')+'</p>'+(top?'<button class="primary" data-lead="'+top.id+'">Review draft →</button>':'<button data-page="Hospitals">View hospitals →</button>')+'</div></div>'+
  '<div class="card distribution"><h2>Lead fit</h2><div class="chart"><div class="ring"><svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="41" stroke="#ebeff4"/>'+
  [high,mid,low].map((num,i)=>'<circle cx="50" cy="50" r="41" pathLength="100" stroke="'+['#128676','#6681de','#bbcae1'][i]+'" stroke-dasharray="'+Math.max(0,100*num/(ranked.length||1)-1)+' 100" stroke-dashoffset="'+(-100*[0,high,high+mid][i]/(ranked.length||1))+'"/>').join('')+'</svg><div><b>'+ranked.length+'</b>leads</div></div><div class="legend">'+['High · 75+','Medium · 50–74','Low · 0–49'].map((x,i)=>'<div><i></i>'+x+'<b>'+[high,mid,low][i]+'</b></div>').join('')+'</div></div></div>';
  bind('[data-stat]',b=>b.onclick=()=>{const i=+b.dataset.stat;navigate(['Hospitals','Hospitals','Outreach','Follow-ups'][i]);if(i===1){$('min').value='75';draw()}});
 }else $('insights').innerHTML='';
 bind('[data-page]',b=>b.onclick=()=>navigate(b.dataset.page));
 if(assistant){answer();return}
 $('listtitle').textContent=home?'Priority hospitals':follow?'Reminder schedule':view==='Outreach'?'Outreach queue':'Hospital directory';
 $('viewall').hidden=!home;$('filters').hidden=home;$('compare').hidden=view!=='Hospitals';
 const q=$('search').value.toLowerCase().trim();
 const visible=ranked.filter(r=>r.score>=+$('min').value&&(!$('stage').value||r.status===$('stage').value)&&
  [r.hospital,r.city,...r.facts.services,r.facts.accreditation,opportunity(r)].join(' ').toLowerCase().includes(q));
 const sorter={score:byFit,beds:(a,b)=>b.facts.beds-a.facts.beds,due:(a,b)=>a.due.localeCompare(b.due),name:(a,b)=>a.hospital.localeCompare(b.hospital)};
 visible.sort(sorter[$('sort').value]);$('count').textContent=visible.length;
 const shown=home?visible.slice(0,5):visible;
 $('list').innerHTML=shown.length?'<div class="lead labels"><span>Hospital</span><span>'+(follow?'Review date':'Opportunity')+'</span><span>Fit score</span><span>Stage</span><span></span></div>'+shown.map((r,i)=>
 '<div class="lead"><div class="identity">'+(view==='Hospitals'?'<input type="checkbox" data-pick="'+r.id+'" aria-label="Compare '+esc(r.hospital)+'" '+(chosen.has(r.id)?'checked':'')+'>':'')+
 '<span class="tile tint'+(i%4)+'">'+icon('Hospitals',19)+'</span><button data-lead="'+r.id+'"><b>'+esc(r.hospital)+'</b><small>'+esc(r.city)+' · '+r.origin+(r.facts.beds?' · '+r.facts.beds+' beds':'')+(r.coverage!=null?' · '+r.coverage+'% evidence':'')+'</small></button></div>'+
 '<span class="opp">'+esc(follow?(dueNow(r)?'Due · ':'')+date(r.due):opportunity(r))+'</span>'+
 '<span class="fit '+(r.score>=75?'high':r.score>=50?'medium':'low')+'">'+r.score+'<svg width="50" height="5"><rect rx="2" width="50" height="5" fill="#e9eef5"/><rect rx="2" width="'+r.score/2+'" height="5" fill="currentColor"/></svg></span>'+
 '<span class="badge '+(r.status==='Approved'?'approved':'')+'">'+r.status+'</span><button data-lead="'+r.id+'" class="arrow" aria-label="Review '+esc(r.hospital)+'">'+icon('right',16)+'</button></div>').join(''):'<div class="empty">No matching leads. Check your filters or start a new search.</div>';
 const update=()=>{$('compare').textContent='Compare ('+chosen.size+'/3)';$('compare').disabled=chosen.size<2};update();
 bind('[data-pick]',b=>b.onchange=()=>{if(b.checked&&chosen.size===3){b.checked=false;toast('Choose up to three hospitals');return}if(b.checked)chosen.add(+b.dataset.pick);else chosen.delete(+b.dataset.pick);update()});
 linkLeads();
}
function linkLeads(){
 bind('[data-lead]',b=>b.onclick=()=>{
  selected=+b.dataset.lead;
  tab=b.dataset.tabopen||'Draft';
  if($('comparison').open)$('comparison').close();
  render(rows.find(r=>r.id===selected));$('drawer').showModal();$('drawer').scrollTop=0;
 });
}
$('compare').onclick=()=>{
 const picks=rows.filter(r=>chosen.has(r.id)).sort(byFit);
 const fields=[['Lead fit',r=>r.score+'/100'],['Evidence coverage',r=>(r.coverage??'—')+'%'],['Outreach readiness',r=>(r.readiness??'—')+'/100'],['Insurance evidence',r=>r.facts.insurance],['Source',r=>r.city+' · '+r.origin],['Beds',r=>r.facts.beds],['Accreditation',r=>r.facts.accreditation],['Services',r=>r.facts.services.join(', ')],['Potential use',opportunity],['Discovery question',r=>r.question],['Leadership',r=>r.facts.leader],['Office email',r=>r.facts.contact],['Stage',r=>r.status]];
 $('comparebody').innerHTML='<table><thead><tr><th>Hospital</th>'+picks.map(r=>'<th><button data-lead="'+r.id+'" data-tabopen="Evidence">'+esc(r.hospital)+' ↗</button></th>').join('')+'</tr></thead><tbody>'+
 fields.map(([label,value])=>'<tr><th>'+label+'</th>'+picks.map(r=>'<td>'+esc(value(r)??'Unknown')+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
 linkLeads();$('comparison').showModal();
};
function queryRecords(q,records){
 let s=q.trim().toLowerCase(), result=records.slice().sort(byFit);
 const restrict=fn=>result=result.filter(fn);
 if(/\b(approved|drafted|pending|unapproved)\b/.test(s))restrict(r=>r.status===(/\bapproved\b/.test(s)?'Approved':'Drafted'));
 if(/\b(due|overdue)\b/.test(s))restrict(dueNow);
 if(/\bhigh (fit|priority)\b/.test(s))restrict(r=>r.score>=75);
 if(/email|contact/.test(s))restrict(r=>r.facts.contact);
 if(/leadership|director/.test(s))restrict(r=>r.facts.leader);
 if(/expanding|expansion|news/.test(s))restrict(r=>r.facts.news&&(!/expan/.test(s)||/expan/i.test(r.facts.news)));
 const limit=s.match(/\btop\s+(\d+)/);
 s=s.replace(/\btop\s+\d+/,'');
 const number=s.match(/(at least|more than|over|above|under|below|less than|>=|>|<)?\s*(\d+)(\+)?\s*(beds?|fit|points?)?/);
 if(number){
  const [,op,n,plus,unit]=number;
  const beds=unit?.startsWith('bed')||/beds?/.test(s)&&!unit;
  restrict(r=>{const x=beds?r.facts.beds:r.score;return x!=null&&(plus||op==='at least'||op==='>='?x>=+n:/under|below|less than|</.test(op)?x<+n:op?x>+n:x===+n)});
 }
 const stop=new Set('the and for all find show about list which hospitals hospital have has with their from this that leads most who what how many why did does are can you score scores scored fit bed beds points above under over below least than more less top ranked best high priority approved drafted pending unapproved due overdue follow ups today email contact public office leadership director expanding expansion news city show give need review rank highest compare'.split(' '));
 const terms=(s.match(/[a-z]{3,}/g)||[]).filter(t=>!stop.has(t));
 for(const term of terms)restrict(r=>{
  const text=[r.hospital,r.city,...r.facts.services,r.facts.accreditation,opportunity(r),r.origin].join(' ').toLowerCase();
  return /^(cardiology|cardiac|heart)$/.test(term)?/cardio|cardiac|heart/.test(text):text.includes(term);
 });
 if(/follow|due/.test(s))result.sort((a,b)=>a.due.localeCompare(b.due));
 return limit?result.slice(0,+limit[1]):result;
}
let queryToken=0;
function answer(ids=null,description=''){
 queryToken++;
 $('interpretation').textContent=description;
 const q=$('question').value;
 const matches=ids?ids.map(id=>scope().find(r=>r.id===id)).filter(Boolean):queryRecords(q,scope());
 $('answer').innerHTML='<h3>'+matches.length+' matching records</h3>'+matches.map(r=>
 '<button class="result" data-lead="'+r.id+'" data-tabopen="Evidence"><b>'+esc(r.hospital)+' ↗</b><small>'+esc(r.city)+' · '+r.origin+' · '+(r.facts.beds??'Unknown')+' beds · '+r.score+'/100 · '+r.status+'</small><span>'+esc(r.facts.services.join(' · '))+'</span><small>'+esc(Object.entries(r.points).filter(x=>x[1]).map(([k,v])=>k+' +'+v).join('  •  '))+'</small></button>').join('')+
 (!matches.length?'<p>No saved records match. Try a shorter search or check the source filter.</p>':'');
 linkLeads();
}
$('interpret').onclick=async()=>{
 const text=$('question').value.trim();
 if(!text){$('question').focus();return}
 const token=++queryToken;
 $('interpret').disabled=true;
 $('interpretation').textContent='Qwen is reading your question…';
 try{
  const {ids,filters}=await api('query',{question:text,origin:$('origin').value});
  if(token!==queryToken)return;
  const summary=Object.entries(filters).filter(([key,v])=>v!=null&&v!==false&&v!==0).map(([key,v])=>key.replaceAll('_',' ')+' '+v).join(' · ');
  answer(ids,'Applied filters · '+summary);
 }catch(err){if(token===queryToken)$('interpretation').textContent=err.message}
 finally{$('interpret').disabled=false}
};
$('questionForm').onsubmit=e=>{e.preventDefault();answer()};
$('examples').innerHTML=['Over 300 beds','High fit in Mumbai','Cardiology','Why did Fortis score 75?','Follow-ups due'].map(q=>'<button data-query="'+q+'">'+q+'</button>').join('');
bind('[data-query]',b=>b.onclick=()=>{$('question').value=b.dataset.query;answer()});
$('viewall').onclick=()=>navigate('Hospitals');
$('menu').innerHTML=icon('menu');$('menu').onclick=()=>document.body.classList.toggle('open');
$('ask').innerHTML=icon('Assistant')+' Ask Wardline';$('ask').onclick=()=>navigate('Assistant');
$('export').innerHTML=icon('Export')+' Export';$('new').innerHTML=icon('plus')+' New research';
$('spark').innerHTML=icon('Assistant',30);$('magnifier').innerHTML=icon('search');
$('drawer').oncancel=e=>{if(!canLeave())e.preventDefault()};
$('drawer').onclose=()=>{dirty=false;selected=null;draw()};
for(const id of ['search','origin','stage','min','sort'])$(id).oninput=()=>{if(id==='origin')chosen.clear();draw()};
bind('[data-close]',b=>b.onclick=()=>{if(canLeave())b.closest('dialog').close()});
function render(r){
 const el=$('detail');
 if(!r){el.textContent='Select a hospital to review its source and draft.';return}
 const approved=r.status==='Approved', ro=approved?' readonly':'', d=r.draft;
 const field=(k,v)=>'<div class="line datum"><span>'+esc(k)+'</span><b>'+esc(v??'Unknown')+'</b></div>';
 const anchor=r.facts.services.find(s=>d.subject.includes(s)&&d.body.includes(s));
 const text=esc(r.text),excerpt=anchor?text.replace(esc(anchor),'<mark>'+esc(anchor)+'</mark>'):text;
 const measures=r.coverage==null?'':'<div class="measures">'+[['Business fit',r.score+'/100'],['Evidence coverage',r.coverage+'%'],['Outreach readiness',r.readiness+'/100']].map(([k,v])=>'<div>'+k+'<b>'+v+'</b></div>').join('')+'</div>';
 const head='<h2>'+esc(r.hospital)+'</h2><div class="sub"><span class="badge '+(approved?'approved':'')+'">'+r.status+'</span>'+esc(r.origin)+' · '+esc(r.model)+' · <a href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">View source ↗</a></div>'+
 measures+'<div class="tags">'+r.facts.services.map(s=>'<span>'+esc(s)+'</span>').join('')+'</div>'+
 '<div class="tabs">'+['Draft','Evidence','History'].map(x=>'<button data-tab="'+x+'" class="'+(tab===x?'current':'')+'">'+x+'</button>').join('')+'</div>';
 let content='';
 if(tab==='Evidence'){
  content='<details class="datum"><summary>How are these scores calculated?</summary><p>Fit uses capacity, clinical breadth, complex care, insurance evidence and accreditation. Missing evidence earns zero. Coverage counts the seven populated fields, including services. It does not measure factual accuracy. Readiness awards 20 for services, 20 for a draft, 15 for leadership, 30 for an office email and 15 for approval.</p></details><div class="note"><b>Potential use · '+esc(opportunity(r))+'</b><p>'+esc(r.question)+'</p></div><h3>Source '+(r.origin==='Sample'?'terms · 29 Dec 2026':'excerpt')+'</h3><div class="note">'+excerpt+'</div>'+field('Beds',r.facts.beds)+field('Accreditation',r.facts.accreditation)+field('Insurance',r.facts.insurance)+field('Leadership',r.facts.leader)+field('Office contact',r.facts.contact)+field('Dated news',r.facts.news)+'<h3>Lead fit · '+r.score+' / 100</h3>'+Object.entries(r.points).map(([k,v])=>field(k,'+'+v)).join('');
 }else if(tab==='History'){
  content=r.history.slice().reverse().map(e=>'<details class="datum"><summary>'+esc(e.action)+' · '+esc(new Date(e.at).toLocaleString())+'</summary><pre>'+esc(JSON.stringify(e.snapshot,null,2))+'</pre></details>').join('');
 }else{
  const followup='<label class="field">Day 4 · '+date(r.due)+'<textarea id="follow_up" rows="3"'+ro+'>'+esc(d.follow_up)+'</textarea></label><p class="sub">Review only if the initial email was sent and remains unanswered.</p>';
  content=(r.facts.contact?'':'<p class="sub">No verified office email. Check the recipient before using this draft.</p>')+(r.draft_source?'<small>'+esc(r.draft_source)+'</small>':'')+(follow?followup:'')+'<label class="field">Subject<input id="subject" maxlength="130" value="'+esc(d.subject)+'"'+ro+'></label>'+
  '<label class="field"><span id="wordcount"></span>Message<textarea id="body" rows="10"'+ro+'>'+esc(d.body)+'</textarea></label>'+
  (follow?'':followup)+'<div class="line bottom"><button id="copy">Copy email</button><div class="actions">'+(approved?'<button data-action="Reopen">Reopen draft</button>':'<button data-action="Save">Save edits</button><button class="primary" data-action="Approve">Approve draft ✓</button>')+'</div></div>';
 }
 el.innerHTML=head+content;
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{if(canLeave()){tab=b.dataset.tab;render(r)}});
 if(tab!=='Draft')return;
 const words=()=>$('body').value.trim().split(/\s+/).filter(Boolean).length;
 const count=()=>$('wordcount').textContent=words()+' / 149 words';count();
 for(const id of ['subject','body','follow_up'])$(id).oninput=()=>{dirty=true;count()};
 $('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('subject').value+'\n\n'+$('body').value);toast('Email copied')}catch{toast('Select the text and copy it manually.')}};
 document.querySelectorAll('[data-action]').forEach(b=>b.onclick=async()=>{
  const draft=Object.fromEntries(['subject','body','follow_up'].map(k=>[k,$(k).value.trim()]));
  const action=b.dataset.action;
  try{
   if(offline){
    if(!words()||words()>149||!draft.follow_up||!r.facts.services.some(s=>draft.subject.includes(s)&&draft.body.includes(s))||!/\bAI\b/.test(draft.body)||!/claim|discharge/i.test(draft.body))throw Error('Keep a verified service in both fields, AI and claims or discharge, a follow-up and 1–149 words.');
    r.draft=draft;r.status=action==='Approve'?'Approved':'Drafted';
    r.readiness=40+(r.facts.leader?15:0)+(r.facts.contact?30:0)+(r.status==='Approved'?15:0);r.history.push({action,at:new Date().toISOString(),snapshot:draft});
    try{localStorage.setItem('wardline-v3',JSON.stringify(memory))}catch{$('footer').textContent='Browser storage unavailable. Export JSON before closing.'}
   }else await api('change',{id:r.id,action,draft,revision:r.history.length});
   dirty=false;await refresh();render(rows.find(row=>row.id===selected));toast(action==='Approve'?'Approved locally. No email sent.':'Changes saved');
  }catch(e){toast(e.message)}
 });
}
async function refresh(){
 try{
  const result=offline?{rows:memory,job:{busy:false,log:[]}}:await api('state');
  rows=result.rows;const job=result.job;busy=job.busy;
  if(!offline){
   $('run').hidden=!job.log.length&&!busy;$('message').textContent=job.message;
   $('log').textContent=job.log.join('\n');$('new').disabled=busy;
  }
  if(!dirty)draw();
  clearTimeout(window.poll);if(busy)window.poll=setTimeout(refresh,2500);
 }catch(e){toast('Connection lost. Restart Wardline and refresh.')}
}
$('method').onchange=()=>$('urlbox').hidden=$('method').value!=='direct';
async function model(){
 if(offline){$('model').textContent='Offline preview';$('modelnote').textContent='5 sample hospitals';return}
 try{
 const m=await api('model');
 $('model').textContent=m.ready?'● Qwen 2.5 · Local':'○ Ollama offline';
 $('hint').textContent=m.ready?'Qwen 2.5 · 3B ready. Research can take several minutes.':'Start Ollama and install qwen2.5:3b. Reopen this window to check again.';
 $('interpret').hidden=!m.ready;$('start').disabled=!m.ready;$('indicator').classList.toggle('ready',m.ready);
 }catch{toast('Could not check Ollama')}
}
$('new').onclick=()=>{if(canLeave()){$('research').showModal();model()}};
$('form').onsubmit=async e=>{
 e.preventDefault();
 try{await api('research',Object.fromEntries(['city','method','limit','urls'].map(k=>[k,$(k).value])));
 $('research').close();$('origin').value='Live';$('stage').value='';$('min').value=0;$('search').value='';navigate('Hospitals');refresh();
 }catch(e){$('hint').textContent=e.message}
};
$('export').onclick=()=>$('downloads').showModal();
if(offline){
 $('new').hidden=true;$('export').textContent='Export JSON ↓';
 $('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(memory,null,2)],{type:'application/json'}));a.download='sample-drafts.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)};
 $('origin').value='Sample';$('origin').disabled=true;
}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}};
model();refresh();
