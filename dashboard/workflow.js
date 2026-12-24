export const SKILLS = ['Process mapping','Requirements analysis','SQL','REST APIs','Workflow design','Python','Client support','Testing','Documentation'];
export const SAMPLE_PROFILE = {name:'Taylor Morgan', skills:['Process mapping','Requirements analysis','SQL','Workflow design','Client support','Testing','Documentation'], region:'Exampleland', experience:3};
export const STATUS = {ready:'Ready',submitted:'Submitted',hold:'Needs review',excluded:'Excluded',duplicate:'Duplicate',unconfirmed:'Unconfirmed'};
const stamp = () => new Date().toISOString();
const job = (id,company,title,category,required,status,extra={})=>({id,company,title,category,required,status,source:'Example ATS',location:'Remote · Exampleland',route:'Career form',...extra});
const INITIAL = [
 job('FL-101','Flowline Labs','Implementation Consultant','Consulting',['Process mapping','Requirements analysis','Workflow design','Client support','Testing'],'ready'),
 job('NC-203','Northstar Cloud','Technical Support Specialist','Support',['REST APIs','SQL','Client support','Testing','Documentation'],'ready'),
 job('ML-106','Meridian Logic','AI Workflow Analyst','AI Solutions',['Workflow design','Python','Requirements analysis','Testing','Documentation'],'ready'),
 job('FD-309','Fielddesk Systems','Associate Business Analyst','Consulting',['Requirements analysis','Process mapping','Documentation','SQL','Testing'],'ready'),
 job('OW-121','Orbitworks','Solutions Consultant','Consulting',['Requirements analysis','Client support','REST APIs','Documentation'],'submitted',{receipt:'DEMO-RCP-OW121',followup:true}),
 job('PR-208','Prism Relay','Customer Enablement Specialist','Support',['Client support','Documentation','Testing','Workflow design'],'submitted',{receipt:'DEMO-RCP-PR208'}),
 job('VL-046','Vela Stack','Operations Analyst','Operations',['Process mapping','SQL','Workflow design','Documentation'],'submitted',{receipt:'DEMO-RCP-VL046'}),
 job('TR-144','Terra Logic','AI Solutions Associate','AI Solutions',['Workflow design','Python','Documentation','Testing'],'hold',{blocker:'Question requires candidate confirmation',question:'Can you describe a workflow validation example?',answer:'I verified a synthetic workflow against expected results and documented the observed exceptions.'}),
 job('SE-311','Signal Eight','Client Implementation Analyst','Consulting',['Requirements analysis','Client support','Testing'],'hold',{blocker:'Remote eligibility unverified',question:'Confirm work location eligibility from the fictional employer listing.',answer:'Employer explicitly accepts candidates in Exampleland.'}),
 job('CV-190','Cove Labs','Product Support Analyst','Support',['REST APIs','Client support','SQL'],'hold',{blocker:'Human verification required',question:'Human verification must be completed outside automation.',unresolvable:true}),
 job('BT-105','Bytebridge','Software Engineer','Engineering',['Python','REST APIs','Testing'],'excluded',{blocker:'Role outside candidate scope'}),
 job('FL-101-R','Flowline Labs','Implementation Consultant (repost)','Consulting',['Process mapping','Requirements analysis'],'duplicate',{requisition:'FL-101',blocker:'Existing canonical requisition'}),
 job('WA-607','WestArc','Business Process Analyst','Operations',['Requirements analysis','Process mapping','SQL'],'unconfirmed',{blocker:'Submission receipt not observed',receipt:'',attempt:'DEMO-ATT-WA607'})
];
const NEW_JOBS = [
 job('CL-522','Clearline Tech','Implementation Analyst','Consulting',['Process mapping','Requirements analysis','Documentation','Workflow design'],'ready'),
 job('BN-241','BrightNode','AI Integration Specialist','AI Solutions',['REST APIs','Python','Workflow design','Testing'],'hold',{blocker:'Question requires candidate confirmation',question:'Confirm REST API integration experience for this fictional example.',answer:'I can describe a fictional integration using documented request and response validation.'}),
 job('AR-731','Arcstream','Customer Success Analyst','Support',['Client support','Documentation','SQL'],'ready',{route:'Recruiting email'}),
 job('FD-309-R','Fielddesk Systems','Associate Business Analyst (repost)','Consulting',['Requirements analysis','SQL'],'duplicate',{requisition:'FD-309',blocker:'Existing canonical requisition'}),
 job('PL-066','Pineleaf Software','Contract Data Assistant','Operations',['SQL','Testing'],'excluded',{blocker:'Non-permanent engagement'})
];
export function score(j,profile){return j.required.length ? Math.round(j.required.filter(s=>profile.skills.includes(s)).length / j.required.length * 100):0}
export function newState(){
 return {version:1, jobs:structuredClone(INITIAL), profile:structuredClone(SAMPLE_PROFILE), discovered:false, runs:0, interval:30, scheduler:false, nextRun:null, log:[
  {at:stamp(),kind:'receipt',message:'Demo receipts loaded for Orbitworks, Prism Relay and Vela Stack.'},
  {at:stamp(),kind:'hold',message:'Three applications queued for human review.'},
  {at:stamp(),kind:'system',message:'Synthetic workspace initialized; 13 fictional records loaded.'}
 ]};
}
export function counts(s){return {total:s.jobs.length, ready:s.jobs.filter(j=>j.status==='ready').length, submitted:s.jobs.filter(j=>j.status==='submitted').length, hold:s.jobs.filter(j=>j.status==='hold').length, excluded:s.jobs.filter(j=>j.status==='excluded').length, duplicate:s.jobs.filter(j=>j.status==='duplicate').length, unconfirmed:s.jobs.filter(j=>j.status==='unconfirmed').length, followups:s.jobs.filter(j=>j.followup).length}}
export function log(s,kind,message){s.log.unshift({at:stamp(),kind,message});s.log=s.log.slice(0,100)}
export function discover(s){
 if(s.discovered){log(s,'system','Discovery cycle complete: no new fictional requisitions.');return 0}
 const seen=new Set(s.jobs.map(j=>j.id));let n=0;
 for(const item of NEW_JOBS){if(!seen.has(item.id)){s.jobs.push(structuredClone(item));seen.add(item.id);n++}}
 s.discovered=true;log(s,'discovery',`Discovery added ${n} fictional listings, including a duplicate and an excluded engagement.`);return n;
}
export function apply(s,id,confirm=true){
 const j=s.jobs.find(x=>x.id===id);
 if(!j || j.status!=='ready') return false;
 j.status='unconfirmed';j.attempt='DEMO-ATT-'+j.id;log(s,'application',`Reserved simulated submission for ${j.company} · ${j.id}.`);
 if(confirm){j.status='submitted';j.receipt='DEMO-RCP-'+j.id;log(s,'receipt',`${j.company} positive mock receipt recorded: ${j.receipt}.`)}
 else {j.blocker='Submission receipt not observed';log(s,'hold',`Unconfirmed attempt held for reconciliation: ${j.company}.`)}
 return true;
}
export function execute(s){let n=0;for(const j of s.jobs)if(j.status==='ready'&&apply(s,j.id))n++;s.runs++;log(s,'system',`Workflow run ${s.runs}: ${n} simulated submission${n===1?'':'s'} confirmed. Held and duplicate jobs skipped.`);return n}
export function resolve(s,id,choice){let j=s.jobs.find(x=>x.id===id);if(!j||j.status!=='hold'||j.unresolvable||!j.answer||choice!==j.answer)return false;j.status='ready';j.reviewedAnswer=j.answer;delete j.blocker;log(s,'review',`Reviewed fictional answer for ${j.company}; moved to Ready.`);return true}
export function followup(s,id){const j=s.jobs.find(x=>x.id===id);if(!j||j.status!=='submitted'||!j.receipt||j.followup)return false;j.followup=true;log(s,'outreach',`Simulated follow-up recorded for ${j.company}. No email sent.`);return true}
export function schedule(s,enabled,minutes){if(![15,30,60].includes(Number(minutes)))return false;s.interval=Number(minutes);s.scheduler=!!enabled;s.nextRun=enabled?Date.now()+s.interval*60000:null;log(s,'system',enabled?`Local demo scheduler enabled · ${s.interval} minutes.`:'Local demo scheduler paused.');return true}
export function cycle(s){const n=discover(s),submitted=execute(s);if(s.scheduler)s.nextRun=Date.now()+s.interval*60000;return {discovered:n,submitted}}
