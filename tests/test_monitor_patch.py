import unittest
from tools.monitor_patch import patch

class MonitorPatchTests(unittest.TestCase):
    def test_patch(self):
        src=b"""require __DIR__ . '/app/system_metrics.php';
'gpu' => collectGpuMetrics()
<h2>NETWORK / INTERFACES</h2><section id="network"></section>
async function refresh(){
const d=await response.json(),m=d.llm.metrics,s=d.system,g=d.gpu.devices[0],p=previous;
"""
        out=patch(src+b"x"*5000000,b"function renderAgents(a) {}")
        self.assertIn(b"renderAgents(d.agents);",out)
        self.assertTrue(out.endswith(b"x"*5000000))
        with self.assertRaises(ValueError):
            patch(out,b"")
        with self.assertRaises(ValueError):
            patch(b"",b"")
