function renderTraining(t) {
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
