function agentToolDescription(x) {
 const descriptions = {
  add_numbers:'Local arithmetic',
  multiply_numbers:'Local arithmetic',
  get_public_audit:'Historical audit projection',
  get_mini_kuzai_v86:'Historical V86 projection',
  get_gogit_monitor:'Historical GOGIT projection',
  get_mini_kuzai_scientific_history:'Historical scientific projection',
  get_github_ci_status:'Observed CI status / current source freshness unknown / not HEAD'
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
