"""Bounded background host sampling. All GPU/host metrics are global."""
import subprocess
import threading
from pathlib import Path
from core.agent_telemetry import Telemetry

def cpu_ticks():
    fields=Path("/proc/stat").read_text().splitlines()[0].split()
    if fields[0]!="cpu":
        raise ValueError("CPU aggregate unavailable")
    ticks=list(map(int,fields[1:9]))
    return sum(ticks),ticks[3]+ticks[4]

def cpu_percent(before,after):
    total=after[0]-before[0]
    idle=after[1]-before[1]
    return round(100*(total-idle)/total,2) if total>0 and 0<=idle<=total else None

def ram_sample():
    values={}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key,_,rest=line.partition(":")
        if key in ("MemTotal","MemAvailable"):
            values[key]=int(rest.split()[0])//1024
    return {"ram_total_mib":values["MemTotal"],"ram_available_mib":values["MemAvailable"]}

def gpu_sample():
    raw=subprocess.check_output(["nvidia-smi",
        "--query-gpu=utilization.gpu,memory.total,memory.used,memory.free,temperature.gpu,power.draw",
        "--format=csv,noheader,nounits"],text=True,timeout=3).splitlines()
    if len(raw)!=1:
        raise ValueError("Expected one GPU")
    cells=raw[0].split(",")
    if len(cells)!=6:
        raise ValueError("Invalid GPU sample")
    result={}
    for i,k in enumerate(("gpu_util_pct","gpu_total_mib","gpu_used_mib","gpu_free_mib","gpu_temp_c","gpu_power_w")):
        try:
            v=float(cells[i].strip()) if i==5 else int(cells[i].strip())
            result[k]=v if 0<=v<=1_000_000 else None
        except ValueError:
            result[k]=None
    return result

class SystemSampler:
    def __init__(self,path,collection_id,interval=1.0):
        self.path,self.collection_id=path,collection_id
        self.interval=max(0.5,interval)
        self.stop_event=threading.Event()
        self.ready=threading.Event()
        self.count=0
        self.errors=0
        self.thread=threading.Thread(target=self._run,daemon=True)

    def start(self):
        self.thread.start()
        self.ready.wait(6)

    def close(self):
        self.stop_event.set()
        self.thread.join(8)
        return not self.thread.is_alive()

    def _run(self):
        try:
            with Telemetry(self.path) as store:
                previous=None
                while not self.stop_event.is_set():
                    sample={}
                    try:
                        current=cpu_ticks()
                        sample["cpu_pct"]=cpu_percent(previous,current) if previous is not None else None
                        previous=current
                        sample.update(ram_sample())
                    except (OSError,ValueError,KeyError,IndexError):
                        self.errors+=1
                    try:
                        sample.update(gpu_sample())
                    except (OSError,ValueError,subprocess.SubprocessError):
                        self.errors+=1
                    try:
                        store.record_system_sample(self.collection_id,sample)
                        self.count+=1
                    except Exception:
                        self.errors+=1
                    self.ready.set()
                    self.stop_event.wait(self.interval)
        except Exception:
            self.errors+=1
        finally:
            self.ready.set()
