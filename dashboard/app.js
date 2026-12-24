import {SKILLS,STATUS,newState,counts,score,discover,execute,apply,resolve,followup,schedule,cycle} from './workflow.js';
const $=s=>document.querySelector(s);
const KEY='job-agent-studio-demo-v1';
let state;
try{const saved=JSON.parse(localStorage.getItem(KEY));state=saved?.version===1&&Array.isArray(saved.jobs)&&saved.profile?.skills?.length?saved:newState()}catch{state=newState()}
let view='overview', query='', filter='all', category='all', toastTimer, shownJob=null;
const labels={overview:'Overview',jobs:'Job discovery',applications:'Applications',handoffs:'Needs review',outreach:'Follow-ups',schedule:'Scheduler',activity:'Audit log'};
const stageColors={ready:'#219884',submitted:'#547aca',hold:'#e6ad56',excluded:'#aab9bf',duplicate:'#a08ab0',unconfirmed:'#de925e'};
const safe=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const time=v=>{try{return new Intl.DateTimeFormat(undefined,{hour:'2-digit',minute:'2-digit'}).format(new Date(v))}catch{return '—'}};
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(state))}catch{}};
function notify(msg){let el=$('#toast');el.textContent=msg;el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>{el.hidden=true},4000)}
const btn=(label,act,cls='btn',more='')=>`<button class="${cls}" data-action="${act}" ${more}>${safe(label)}</button>`;
const pageHead=(title,desc,actions='')=>`<div class="page-head"><div><h1>${safe(title)}</h1><p>${safe(desc)}</p></div>${actions?`<div class="actions">${actions}</div>`:''}</div>`;
const badge=j=>`<span class="status ${safe(j.status)}">${safe(STATUS[j.status]||j.status)}</span>`;
const fit=j=>`<div class="score"><span>${score(j,state.profile)}%</span><span class="track" role="img" aria-label="${score(j,state.profile)} percent skill match"><i style="width:${score(j,state.profile)}%"></i></span></div>`;
const empty=(title,desc='')=>`<div class="empty"><strong>${safe(title)}</strong>${safe(desc)}</div>`;
const metric=(label,value,detail,icon,tone)=>`<div class="metric"><div class="metric-top">${safe(label)}<span class="metric-icon ${tone}">${icon}</span></div><b>${value}</b><small>${safe(detail)}</small></div>`;
function jobTable(jobs,{title='Job queue',overview=false}={}){
 return `<section class="panel table-panel"><div class="table-head"><h2>${safe(title)}</h2>${overview?btn('View all jobs','view-jobs','btn subtle'):btn('Export CSV','export','btn small')}</div>${jobs.length?`<div class="table-wrap"><table class="jobs-table"><thead><tr><th>Role / company</th><th>Match</th><th>Status</th><th>Route</th><th>Action</th></tr></thead><tbody>${jobs.map(j=>`<tr><td><button class="job-title" data-action="details" data-id="${safe(j.id)}">${safe(j.title)}</button><span class="company">${safe(j.company)} · ${safe(j.id)}</span></td><td>${fit(j)}</td><td>${badge(j)}</td><td>${safe(j.route)}</td><td>${btn(j.status==='ready'?'Review & apply':'Details','details','btn small',`data-id="${safe(j.id)}"`)}</td></tr>`).join('')}</tbody></table></div><div class="table-foot"><span>${jobs.length} fictional record${jobs.length===1?'':'s'}</span><span>Matches derived from sample profile</span></div>`:empty('No matching jobs','Change filters or run discovery.')}</section>`
}
function pipeline(){
 const c=counts(state);
 const order=['ready','submitted','hold','unconfirmed','excluded','duplicate'];
 return `<section class="panel"><div class="panel-head"><h2>Application pipeline</h2><span class="muted">Fictional requisitions</span></div><div class="pipeline-caption"><strong>${c.total} total records</strong><span>${c.submitted} confirmed mock receipts</span></div><div class="pipeline" aria-label="Application stage distribution">${order.filter(k=>c[k]).map(k=>`<div class="segment" style="background:${stageColors[k]};flex:${c[k]}" title="${STATUS[k]}: ${c[k]}"></div>`).join('')}</div><div class="stage-list">${order.map(k=>`<div class="stage"><span class="legend" style="background:${stageColors[k]}"></span>${STATUS[k]}<strong>${c[k]}</strong></div>`).join('')}</div></section>`
}
function workflowPanel(){
 const c=counts(state);
 let steps=[['⌕','Discover & screen',`${c.total} synthetic roles evaluated`,'Complete'],['✓','Review & execute',`${c.ready} approved plans ready to simulate`,c.ready?'Ready':'No queue'],['≋','Verify & reconcile',`${c.submitted} confirmed · ${c.unconfirmed} uncertain`,'Tracked']];
 return `<section class="panel"><div class="panel-head"><h2>Workflow execution</h2><span class="muted">${state.runs} run${state.runs===1?'':'s'}</span></div><div class="run-box">${steps.map(s=>`<div class="flow-step"><span class="step-icon">${s[0]}</span><div class="step-text"><strong>${s[1]}</strong><small>${s[2]}</small></div><span class="step-state">${s[3]}</span></div>`).join('')}</div></section>`
}
const profile=()=>`<div class="profile-summary"><div class="avatar">TM</div><div><strong>Sample candidate: ${safe(state.profile.name)}</strong><br><small>${state.profile.region} · ${state.profile.experience} years of fictional experience</small></div><span>${btn('Adjust sample skills','profile','btn small')}</span></div>`;
function overview(){
 const c=counts(state);
 let prioritized=[...state.jobs].filter(j=>j.status==='ready'||j.status==='hold').sort((a,b)=>(a.status==='ready'?-1:1)-(b.status==='ready'?-1:1)||score(b,state.profile)-score(a,state.profile));
 if(!prioritized.length)prioritized=state.jobs.filter(j=>j.status==='submitted');
 return pageHead('Application overview','Monitor discovery, candidate fit and verified outcomes in a single workspace.',btn('Find demo jobs','discover','btn')+btn('Run demo workflow','cycle','btn primary'))+
 `<div class="metrics">${metric('Total listings',c.total,'Fictional discovered jobs','▤','blue')}${metric('Ready to apply',c.ready,'Approved demo queue','✓','teal')}${metric('Mock submissions',c.submitted,'Positive receipts recorded','≋','blue')}${metric('Needs review',c.hold,'Candidate or human input','!','orange')}</div><div class="overview-grid">${pipeline()}${workflowPanel()}</div>`+
 jobTable(prioritized.slice(0,5),{title:'Priority queue',overview:true})+
 `<section class="panel" style="margin-top:20px"><div class="panel-head"><h2>Recent activity</h2>${btn('Audit log','view-activity','btn subtle')}</div>${events(state.log.slice(0,3))}</section>`
}
function matches(j){return (filter==='all'||j.status===filter)&&(category==='all'||j.category===category)&&(!query||[j.title,j.company,j.id,j.category].join(' ').toLowerCase().includes(query.toLowerCase()))}
function jobsPage(){
 const cats=[...new Set(state.jobs.map(j=>j.category))].sort();
 return pageHead('Job discovery','Inspect official-source-style listings, skill match explanations and qualification decisions.',btn('Find demo jobs','discover','btn primary'))+
 profile()+`<div class="controls"><div class="search"><input id="search" placeholder="Search roles, companies or requisitions" aria-label="Search jobs" value="${safe(query)}"></div><select id="status-filter" aria-label="Filter status"><option value="all">All statuses</option>${Object.entries(STATUS).map(([k,v])=>`<option value="${k}" ${filter===k?'selected':''}>${v}</option>`).join('')}</select><select id="category-filter" aria-label="Filter role family"><option value="all">All role families</option>${cats.map(c=>`<option ${category===c?'selected':''}>${safe(c)}</option>`).join('')}</select></div><div id="results">${jobTable(state.jobs.filter(matches).sort((a,b)=>score(b,state.profile)-score(a,state.profile)),{title:'Discovered jobs'})}</div>`
}
function applicationsPage(){
 const list=state.jobs.filter(j=>(j.status==='submitted'||j.status==='unconfirmed'||j.status==='ready')&&(filter==='all'||filter===j.status));
 const c=counts(state);
 return pageHead('Applications','Apply to reviewed demo plans, inspect mock receipts and reconcile uncertain attempts.',btn('Run ready queue','execute','btn primary'))+
 `<div class="metrics">${metric('Ready',c.ready,'Can run after review','✓','teal')}${metric('Submitted',c.submitted,'Mock receipt confirmed','≋','blue')}${metric('Unconfirmed',c.unconfirmed,'Do not retry automatically','!','orange')}${metric('Follow-ups',c.followups,'Simulated outreach sent','✉','teal')}</div><div class="tabs">${[['all','All'],['ready','Ready'],['submitted','Submitted'],['unconfirmed','Unconfirmed']].map(([k,name])=>`<button class="tab ${filter===k?'active':''}" data-action="filter" data-filter="${k}">${name}</button>`).join('')}</div>${jobTable(list,{title:'Application ledger'})}`
}
function handoffs(){
 const list=state.jobs.filter(j=>j.status==='hold'||j.status==='unconfirmed');
 return pageHead('Needs review','Resolve fictional requirements before execution. Uncertain receipts and verification gates require manual attention.')+
 (list.length?`<div class="grid-two">${list.map(j=>`<section class="panel job-card"><div class="meta"><span class="company">${safe(j.company)} · ${safe(j.id)}</span>${badge(j)}</div><h2>${safe(j.title)}</h2><div class="question"><strong>${safe(j.blocker||'Review needed')}</strong>${safe(j.question||'No positive receipt was observed. Never automatically resubmit an uncertain application.')}</div>${j.answer&&!j.unresolvable?`<label class="field">Approved fictional response<select id="answer-${safe(j.id)}"><option value="">Choose reviewed answer</option><option value="approved">${safe(j.answer)}</option></select></label>${btn('Resolve & move to Ready','resolve','btn primary',`data-id="${j.id}"`)}`:`<p>${j.status==='unconfirmed'?'Reconciliation requires independent receipt verification.':'Verification cannot be completed by the demo automation.'}</p>${btn('View details','details','btn',`data-id="${j.id}"`)}`}</section>`).join('')}</div>`:empty('No pending reviews','New unresolved requirements will appear here.'))
}
function outreach(){
 const list=state.jobs.filter(j=>j.status==='submitted');
 return pageHead('Recruiter follow-ups','Review and simulate a follow-up only after a positive mock application receipt.')+
 (list.length?`<div class="grid-two">${list.map(j=>`<section class="panel job-card"><div class="meta"><span class="company">${safe(j.company)} · ${safe(j.id)}</span><span class="status ${j.followup?'submitted':'ready'}">${j.followup?'Follow-up logged':'Eligible'}</span></div><h2>${safe(j.title)}</h2><div class="question"><strong>Reviewed demo message</strong>Thank you for considering my synthetic application for the ${safe(j.title)} position. I would welcome the opportunity to discuss the role.</div><div class="receipt">${safe(j.receipt)}</div>${j.followup?'<p>Simulated follow-up already recorded. Duplicate outreach blocked.</p>':btn('Simulate follow-up','followup','btn primary',`data-id="${safe(j.id)}"`)}</section>`).join('')}</div>`:empty('No confirmed applications','Run the demo workflow to make jobs eligible for follow-up.'))
}
function scheduler(){
 return pageHead('Workflow scheduler','Control repeated simulation cycles in the open browser tab. No real background tasks are installed.')+
 `<div class="grid-two"><section class="panel schedule-card"><div class="panel-head"><h2>Recurring demo run</h2><span class="status ${state.scheduler?'ready':'excluded'}">${state.scheduler?'Enabled':'Paused'}</span></div><label class="toggle"><input type="checkbox" id="schedule-toggle" ${state.scheduler?'checked':''}> Enable local scheduler</label><label class="field">Interval<select id="schedule-interval" aria-label="Schedule interval">${[15,30,60].map(n=>`<option value="${n}" ${n===state.interval?'selected':''}>Every ${n} minutes</option>`).join('')}</select></label><div class="schedule-info"><div><strong>${state.scheduler?'Next local run':'No scheduled run'}</strong><small id="next-run">${state.scheduler?time(state.nextRun):'Enable to schedule a simulation'}</small></div><span class="metric-icon teal">◷</span></div><div class="actions">${btn('Save schedule','save-schedule','btn primary')}${btn('Run cycle now','cycle','btn')}</div></section><section class="panel"><div class="panel-head"><h2>Cycle sequence</h2></div><div class="run-box">${[['⌕','Discover','Load fictional listings and suppress duplicate keys.'],['✓','Screen & match','Apply eligibility gates and compute skill overlap.'],['!','Review','Keep unanswered questions on hold.'],['≋','Execute & verify','Record mock positive receipts and skip uncertain attempts.']].map(s=>`<div class="flow-step"><span class="step-icon">${s[0]}</span><div class="step-text"><strong>${s[1]}</strong><small>${s[2]}</small></div></div>`).join('')}</div><hr><p class="muted">For real scheduled applications, see the Python runtime and configuration guide in the GitHub repository.</p><a class="btn" href="https://github.com/asfank/ai-job-search-agent/blob/main/workflows/live-configuration.md" target="_blank" rel="noopener noreferrer">Runtime setup</a></section></div>`
}
const eventIcons={system:'≋',receipt:'✓',hold:'!',discovery:'⌕',review:'✓',application:'▤',outreach:'✉'};
function events(list){return list.length?`<div class="event-list">${list.map(e=>`<div class="event"><span class="event-icon">${eventIcons[e.kind]||'·'}</span><div class="event-message">${safe(e.message)}<span>${safe(e.kind.charAt(0).toUpperCase()+e.kind.slice(1))}</span></div><span class="event-time">${time(e.at)}</span></div>`).join('')}</div>`:empty('No events')}
function activity(){return pageHead('Audit log','Every simulated decision and action is traceable. Export the fictional ledger for inspection.',btn('Export JSON','export-json','btn primary'))+`<section class="panel"><div class="panel-head"><h2>Activity feed</h2><span class="muted">${state.log.length} events</span></div>${events(state.log)}</section>`}
function render(){
 const c=counts(state);$('#nav-jobs').textContent=c.total;$('#nav-apps').textContent=c.submitted;$('#nav-holds').textContent=c.hold+c.unconfirmed;
 $('#crumb').textContent=labels[view];document.querySelectorAll('[data-view]').forEach(el=>{el.classList.toggle('active',el.dataset.view===view);if(el.dataset.view===view)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current')});
 const fn={overview,jobs:jobsPage,applications:applicationsPage,handoffs,outreach,schedule:scheduler,activity};
 $('#view').innerHTML=fn[view]();save();
}
function go(name){if(!labels[name])return;view=name;filter='all';category='all';query='';render();$('#sidebar').classList.remove('show');$('#menu-toggle').setAttribute('aria-expanded','false');window.scrollTo({top:0,behavior:'instant'})}
function showJob(id){
 const j=state.jobs.find(x=>x.id===id);if(!j)return;shownJob=id;
 const d=$('#job-dialog');$('#dialog-body').innerHTML=`<header class="dialog-header"><div><span class="company">${safe(j.company)} · ${safe(j.id)}</span><h2>${safe(j.title)}</h2>${badge(j)}</div><button class="close-dialog" data-action="close" aria-label="Close job details">×</button></header><div class="dialog-section"><div class="detail-grid"><div><small>Work location</small><strong>${safe(j.location)}</strong></div><div><small>Application route</small><strong>${safe(j.route)}</strong></div><div><small>Role family</small><strong>${safe(j.category)}</strong></div><div><small>Job source</small><strong>Fictional ATS</strong></div></div><hr><h3>Sample skills match · ${score(j,state.profile)}%</h3><div class="chips">${j.required.map(s=>`<span class="chip ${state.profile.skills.includes(s)?'matched':'missing'}">${state.profile.skills.includes(s)?'✓ ':''}${safe(s)}</span>`).join('')}</div><p class="muted">Fit score is skill overlap, not a hiring prediction or a guarantee of eligibility.</p>${j.blocker?`<div class="question"><strong>Decision reason</strong>${safe(j.blocker)}</div>`:''}${j.receipt?`<div class="receipt">Receipt: ${safe(j.receipt)}</div>`:''}${j.attempt&&!j.receipt?`<div class="question">Reserved attempt: ${safe(j.attempt)}</div>`:''}${j.status==='ready'?'<div class="question"><strong>Simulated submission plan</strong>Approved fictional answer set and attachment; no external website or inbox is contacted.</div>':''}</div><div class="dialog-action">${btn('Close','close','btn')}${j.status==='ready'?btn('Simulate submit','apply','btn primary',`data-id="${safe(j.id)}"`):''}${j.status==='hold'?btn('Review questions','go-review','btn primary'):''}${j.status==='submitted'&&!j.followup?btn('Simulate follow-up','followup','btn primary',`data-id="${safe(j.id)}"`):''}</div>`;
 if(!d.open)d.showModal();
}
function profileDialog(){shownJob=null;$('#dialog-body').innerHTML=`<header class="dialog-header"><div><h2>Sample candidate skills</h2><p class="muted">Toggle fictional skills to explore match-score changes.</p></div><button class="close-dialog" data-action="close" aria-label="Close">×</button></header><div class="dialog-section">${SKILLS.map(s=>`<label class="toggle"><input type="checkbox" class="skill-check" value="${safe(s)}" ${state.profile.skills.includes(s)?'checked':''}>${safe(s)}</label>`).join('')}</div><div class="dialog-action">${btn('Cancel','close','btn')}${btn('Save demo profile','save-profile','btn primary')}</div>`;$('#job-dialog').showModal()}
function download(data,name,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function handle(act,id,el){
 if(act.startsWith('view-'))return go(act.slice(5));
 switch(act){
  case 'discover':{const n=discover(state);render();notify(n?`${n} fictional listings added. Review the queue.`:'No new fictional listings. Duplicate checks preserved.');break}
  case 'cycle':{const r=cycle(state);render();notify(`Cycle: ${r.discovered} new listings · ${r.submitted} mock submissions.`);break}
  case 'execute':{const n=execute(state);render();notify(`${n} simulated submission${n===1?'':'s'} confirmed.`);break}
  case 'details':showJob(id);break;
  case 'apply':if(apply(state,id)){notify('Mock positive receipt recorded.');render();showJob(id)}break;
  case 'resolve':{const j=state.jobs.find(x=>x.id===id);if($('#answer-'+id)?.value!=='approved'){notify('Choose the reviewed fictional answer first.');break}if(resolve(state,id,j.answer)){render();notify('Review resolved. Job moved to Ready.')}break}
  case 'followup':if(followup(state,id)){render();notify('Simulated follow-up logged. No email sent.');if($('#job-dialog').open&&shownJob)showJob(shownJob)}break;
  case 'go-review':$('#job-dialog').close();go('handoffs');break;
  case 'close':$('#job-dialog').close();break;
  case 'profile':profileDialog();break;
  case 'save-profile':{const values=[...document.querySelectorAll('.skill-check:checked')].map(x=>x.value);if(!values.length){notify('Select at least one sample skill.');break}state.profile.skills=values;$('#job-dialog').close();render();notify('Sample skill matches recalculated.');break}
  case 'filter':filter=el.dataset.filter;render();break;
  case 'save-schedule':schedule(state,$('#schedule-toggle').checked,Number($('#schedule-interval').value));render();notify(state.scheduler?'Local scheduler enabled while the tab is open.':'Local scheduler paused.');break;
  case 'export':{const rows=(view==='jobs'?state.jobs.filter(matches):state.jobs.filter(j=>['ready','submitted','unconfirmed'].includes(j.status)&&(filter==='all'||j.status===filter)));let csv=[['id','company','role','match','status','mock_receipt'],...rows.map(j=>[j.id,j.company,j.title,score(j,state.profile),STATUS[j.status],j.receipt||''])].map(row=>row.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(',')).join('\n');download(csv,'synthetic-job-ledger.csv','text/csv');notify('Synthetic job ledger exported.');break}
  case 'export-json':download(JSON.stringify({scope:'synthetic demo; no external actions',jobs:state.jobs,log:state.log},null,2),'synthetic-job-agent-audit.json','application/json');notify('Synthetic audit log exported.');break;
 }
}
document.addEventListener('click',e=>{let nav=e.target.closest('[data-view]'),action=e.target.closest('[data-action]');if(nav)go(nav.dataset.view);else if(action)handle(action.dataset.action,action.dataset.id,action)});
$('#menu-toggle').addEventListener('click',()=>{let open=$('#sidebar').classList.toggle('show');$('#menu-toggle').setAttribute('aria-expanded',String(open))});
$('#reset').addEventListener('click',()=>{if(confirm('Reset all fictional demo records and local activity?')){state=newState();go('overview');notify('Demo reset.')}});
document.addEventListener('input',e=>{if(e.target.id==='search'){query=e.target.value;$('#results').innerHTML=jobTable(state.jobs.filter(matches).sort((a,b)=>score(b,state.profile)-score(a,state.profile)),{title:'Discovered jobs'})}});
document.addEventListener('change',e=>{if(e.target.id==='status-filter'||e.target.id==='category-filter'){if(e.target.id==='status-filter')filter=e.target.value;else category=e.target.value;$('#results').innerHTML=jobTable(state.jobs.filter(matches).sort((a,b)=>score(b,state.profile)-score(a,state.profile)),{title:'Discovered jobs'})}});
$('#job-dialog').addEventListener('click',e=>{if(e.target===$('#job-dialog'))$('#job-dialog').close()});
$('#job-dialog').addEventListener('close',()=>{shownJob=null});
setInterval(()=>{if(state.scheduler&&state.nextRun&&Date.now()>=state.nextRun){const r=cycle(state);render();notify(`Local cycle completed: ${r.submitted} mock submissions.`)}},1000);
render();
