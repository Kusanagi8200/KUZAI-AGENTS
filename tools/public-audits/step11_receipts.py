"""Historical receipt qualification; no publication or release authorization."""
import os
import socket
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from core.flow_receipt_source import historical_v86
if __name__=="__main__":
    ok=os.geteuid()==0 and socket.gethostname().split(".")[0]=="fhc2" and historical_v86()
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print(f"HISTORICAL_RECEIPTS_PASS={int(ok)}")
