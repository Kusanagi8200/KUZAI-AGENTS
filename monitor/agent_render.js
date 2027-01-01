function agentToolDescription(x) {
 const descriptions = {
  add_numbers:'Local arithmetic',
  multiply_numbers:'Local arithmetic',
  get_public_audit:'Historical audit projection',
  get_mini_kuzai_v86:'Historical V86 projection',
  get_gogit_monitor:'Historical GOGIT projection',
  get_mini_kuzai_scientific_history:'Historical scientific projection',
  get_github_ci_status:'Observed CI status / current source freshness unknown / not HEAD',
  get_kuzai_train_status:'Historical KUZAI-TRAIN qualification / live training and resources unknown',
  get_kuzai_train_live:'Training telemetry consultation / not training authorization',
  get_mini_kuzai_v87_result:'Historical synthetic GPU qualification / not scientific training'
 };
 const name=Object.hasOwn(descriptions,x?.tool_name)?x.tool_name:'UNKNOWN';
 if (name==='UNKNOWN') return 'UNKNOWN / unclassified tool (not PASS)';
 const status=x?.status==='accepted'?'accepted':x?.status==='rejected'?'rejected':'UNKNOWN';
 return name+': '+status+' / '+descriptions[name];
}
function renderAgents(a) {
 const cards=[];
 if (!a?.available) { render('agents',[['Telemetry','Unavailable / stale']]); return; }
 cards.push(['Telemetry snapshot age',unit(a.age_ms,'ms')],
  ['Telemetry scope','Agent request/tool metadata only; tool acceptance is not evidence of upstream PASS']);
 const routes=[
  ['KUZ-AUDIT','get_gogit_monitor'],
  ['KUZ-MINI','get_mini_kuzai_scientific_history'],
  ['KUZ-CI','get_github_ci_status']
 ];
 for (const [id,tool] of routes) {
  const t=a.snapshot.tasks.find(t=>t.agent_id===id && t.tools.some(x=>x.tool_name===tool));
  const observed=t?.status==='success' && t.requests.length===2 &&
   t.requests.every(r=>r.status==='ok') && t.tools.length===1 &&
   t.tools[0].turn===1 && t.tools[0].status==='accepted';
  cards.push(['DEV-FLOW / '+id,observed?'Observed / not release authorization':'Not qualified in retained telemetry']);
 }
 const train=a.snapshot.tasks.find(t=>t.agent_id==='KUZ-MINI' && t.tools.some(x=>x.tool_name==='get_kuzai_train_status'));
 const trainRead=train?.status==='success' && train.requests.length===2 && train.requests.every(r=>r.status==='ok') &&
  train.tools.length===1 && train.tools[0].turn===1 && train.tools[0].status==='accepted';
 cards.push(['KUZAI-TRAIN / consultation',trainRead?'Historical read observed / live training and resources unknown':'Not qualified in retained telemetry / live state unknown']);

 const liveRead=a.snapshot.tasks.find(t=>t.agent_id==='KUZ-MINI' &&
  t.tools.some(x=>x.tool_name==='get_kuzai_train_live'));
 const liveConsulted=liveRead?.status==='success' &&
  liveRead.requests.length===2 &&
  liveRead.requests.every(r=>r.status==='ok') &&
  liveRead.tools.length===1 &&
  liveRead.tools[0].turn===1 &&
  liveRead.tools[0].status==='accepted';
 cards.push(['KUZAI-TRAIN / live consultation',
  liveConsulted?'Read observed / not proof of active training':
  'Not qualified in retained telemetry']);
 cards.push(['DEV-FLOW / publication evidence','Not verified by live agent telemetry'],
  ['DEV-FLOW / START and FINAL','External authorization required']);
 for (const id of a.snapshot.agents) {
  const tasks=a.snapshot.tasks.filter(t=>t.agent_id===id);
  const t=tasks[0], r=t?.requests?.at(-1);
  cards.push([id,t?.status??'No recorded task'],
   [id+' / recent tasks',number(tasks.length)],
   [id+' / latest request tokens (in / out / total)',[r?.prompt_tokens,r?.completion_tokens,r?.total_tokens].map(v=>number(v)).join(' / ')],
   [id+' / TTFT',unit(r?.ttft_ms,'ms')],
   [id+' / generation',unit(r?.generation_tokens_s,'tok/s',2)],
   [id+' / request duration',unit(r?.elapsed_ms,'ms')],
   [id+' / latest tools',(t?.tools??[]).map(agentToolDescription).join(', ')||'N/A'],
   [id+' / batch',t?.batch_id??'N/A']);
 }
 render('agents',cards);
}
