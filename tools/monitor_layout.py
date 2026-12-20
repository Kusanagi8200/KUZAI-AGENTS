"""Reproduce the validated FHC2 monitor layout with strict anchors."""
def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Layout anchor missing or ambiguous")
    return source.replace(old, new, 1)

CSS = b"""
/* KUZAI-MONITOR - Final card inversion */
main h2 { background:#fff !important; color:#000 !important; padding:6px 10px; }
main .metric:not(:first-child), main canvas, main section:not(#live) .metric {border-color:#666;}
#status-bar {display:flex;justify-content:space-between;align-items:center;gap:12px;background:#fff;color:#000;padding:6px 10px;margin:12px 0;}
#status-bar #status, #active-model {color:#000 !important;background:transparent !important;margin:0;padding:0;font-size:inherit;overflow-wrap:anywhere;}
#status-bar #status {text-align:right;}
#active-model {text-transform:uppercase;}
main.monitor-main section .metric, main.monitor-main section .metric:hover {background:#000 !important;}
main.monitor-main section .metric .label {background:#fff !important;color:#000 !important;padding:4px 6px;}
main.monitor-main section .metric .value {background:#000 !important;color:#fff !important;padding:4px 6px;text-shadow:none !important;}
main.monitor-main section .metric:hover .label {background:#000 !important;color:#fff !important;}
main.monitor-main section .metric:hover .value {background:#fff !important;color:#000 !important;text-shadow:none !important;}
"""
def layout(source):
    if b'Final card inversion' in source:
        raise ValueError("Layout already installed")
    section = b'<h2>KUZAI / AGENTS</h2><section id="agents"></section>'
    source = replace(source, section, b'')
    anchors = (
        (b'<h2>LLM / HISTORICAL COUNTERS & REQUESTS</h2>', section+b'\n<h2>LLM / HISTORICAL COUNTERS & REQUESTS</h2>'),
        (b'</style>', CSS+b'</style>'),
        (b'<div id="status" role="status">Connecting</div>', b'<div id="status-bar"><span id="active-model">MODEL / CONNECTING</span><span id="status" role="status">CONNECTING</span></div>'),
        (b'top=22,bottom=h-32', b'top=40,bottom=h-32'),
        (b'ctx.fillText("decode/s",12,14);', b'ctx.fillText("decode/s",12,16);'),
        (b'card.append(l,v);return card;', b"""if(label.endsWith(' / batch')){v.style.fontSize='10px';v.style.overflowWrap='anywhere';v.style.wordBreak='break-all';}
  if(label==='Measurement status'){
   card.style.cssText='grid-column:1/-1;background:#fff;color:#000;padding:6px 10px;display:flex;align-items:center;gap:12px;';
   l.style.cssText='color:#000;font-size:inherit;text-transform:uppercase;';
   v.style.cssText='color:#000;font-size:inherit;margin:0;text-transform:uppercase;';
  }
  if(!label.endsWith(' / batch')){
   const heading=document.querySelector('main h2');
   if(heading)v.style.fontSize=getComputedStyle(heading).fontSize;
   v.style.overflowWrap='anywhere';
  }
  card.append(l,v);return card;"""),
        (b"document.getElementById('status').textContent=(d.llm.available&&d.gpu.available?'ONLINE':'DEGRADED')+' / '+new Date().toLocaleTimeString();", b"""document.getElementById('active-model').textContent=d.llm.model??'MODEL / UNAVAILABLE';
  document.getElementById('status').textContent=(d.llm.available&&d.gpu.available?'ONLINE':'DEGRADED')+' / '+new Date().toLocaleTimeString('fr-FR',{hour12:false});"""),
    )
    for old,new in anchors:
        source=replace(source,old,new)
    return source
