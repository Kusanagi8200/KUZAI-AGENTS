import unittest
from tools.monitor_layout import layout

class LayoutTests(unittest.TestCase):
    def test_layout(self):
        src=b"""</style>
<div id="status" role="status">Connecting</div>
<h2>LLM / HISTORICAL COUNTERS & REQUESTS</h2>
<h2>KUZAI / AGENTS</h2><section id="agents"></section>
top=22,bottom=h-32
ctx.fillText("decode/s",12,14);
card.append(l,v);return card;
document.getElementById('status').textContent=(d.llm.available&&d.gpu.available?'ONLINE':'DEGRADED')+' / '+new Date().toLocaleTimeString();
"""
        out=layout(src)
        self.assertLess(out.index(b'KUZAI / AGENTS'),out.index(b'LLM / HISTORICAL'))
        self.assertIn(b'.metric:hover .value {background:#fff',out)
        self.assertIn(b'd.llm.model',out)
        self.assertIn(b'getComputedStyle(heading).fontSize',out)
        with self.assertRaises(ValueError):
            layout(out)
        with self.assertRaises(ValueError):
            layout(src.replace(b'</style>',b''))
