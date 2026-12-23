const trainingHistory = [];
let trainingRun = null;

function plotTraining(id, fields) {
 const canvas=document.getElementById(id);
 if (!canvas) return;

 const ctx=canvas.getContext('2d');
 const w=canvas.width,h=canvas.height;
 ctx.clearRect(0,0,w,h);

 const colors=['#ffffff','#00ffff'];
 const values=trainingHistory.flatMap(
  x=>fields.map(k=>x[k])
 ).filter(v=>typeof v==='number' && Number.isFinite(v));

 ctx.font='14px sans-serif';
 ctx.fillStyle='#ffffff';

 if (values.length<2) {
  ctx.fillText('Waiting for live samples',20,30);
  return;
 }

 const min=Math.min(...values);
 const max=Math.max(...values);
 const span=max-min || 1;

 fields.forEach((field,index)=>{
  ctx.strokeStyle=colors[index%colors.length];
  ctx.lineWidth=2;
  ctx.beginPath();

  let started=false;

  trainingHistory.forEach((sample,i)=>{
   const v=sample[field];

   if (typeof v!=='number' || !Number.isFinite(v)) {
    started=false;
    return;
   }

   const x=20+i*(w-40)/Math.max(1,trainingHistory.length-1);
   const y=h-30-(v-min)*(h-65)/span;

   if (started) ctx.lineTo(x,y);
   else ctx.moveTo(x,y);

   started=true;
  });

  ctx.stroke();
  ctx.fillStyle=colors[index%colors.length];
  ctx.fillText(field,20+index*250,20);
 });
}

function updateTrainingHistory(t) {
 if (!t?.available || !t.live || t.state!=='RUNNING_OBSERVED') {
  trainingHistory.length=0;
  trainingRun=null;
 } else {
  if (trainingRun!==t.run_id) {
   trainingHistory.length=0;
   trainingRun=t.run_id;
  }

  const previous=trainingHistory.at(-1);

  if (previous && t.optimizer_steps<previous.optimizer_steps)
   trainingHistory.length=0;

  trainingHistory.push({
   optimizer_steps:t.optimizer_steps,
   train_loss:t.train_loss,
   validation_loss:t.validation_loss,
   tokens_per_second:t.tokens_per_second,
   step_budget_percent:t.step_budget_percent,
   token_budget_percent:t.token_budget_percent
  });

  if (trainingHistory.length>360)
   trainingHistory.shift();
 }

 plotTraining('training-loss',['train_loss','validation_loss']);
 plotTraining('training-rate',['tokens_per_second']);
 plotTraining('training-progress',['step_budget_percent','token_budget_percent']);
}

function renderTraining(t) {
 updateTrainingHistory(t);
 const fmt=(v,s='')=>typeof v==='number' && Number.isFinite(v)
  ? v.toLocaleString('en-US',{maximumFractionDigits:6})+(s?' '+s:'')
  : 'N/A';

 if (!t?.available) {
  render('training',[['Telemetry','Unavailable / stale']]);
  return;
 }

 render('training',[
  ['Run',t.run_id],
  ['State',t.state],
  ['Snapshot age',fmt(t.age_seconds,'s')],
  ['Optimizer steps',fmt(t.optimizer_steps)+' / '+fmt(t.max_optimizer_steps)],
  ['Exposure tokens',fmt(t.exposure_tokens)+' / '+fmt(t.max_exposure_tokens)],
  ['Step budget',fmt(t.step_budget_percent,'%')],
  ['Token budget',fmt(t.token_budget_percent,'%')],
  ['Training loss',fmt(t.train_loss)],
  ['Validation loss',fmt(t.validation_loss)],
  ['Learning rate',fmt(t.learning_rate)],
  ['Gradient norm',fmt(t.preclip_gradient_norm)],
  ['Training throughput',fmt(t.tokens_per_second,'tok/s')],
  ['Step duration',fmt(t.seconds_per_step,'s')],
  ['Elapsed',fmt(t.elapsed_seconds,'s')],
  ['Estimated budget ETA',fmt(t.eta_seconds,'s')],
  ['Scope','Read-only / no training authority']
 ]);
}
