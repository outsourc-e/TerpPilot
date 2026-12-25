"""Starts and stops one disposable Order Desk window. Only ever kills its own process."""
from here import LAB, ROOT, SCRATCH
import aside, json, os, subprocess, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
SCRATCH = Path(SCRATCH)

class Desk:
    def __init__(self, tag="desk", script="order_desk.ps1", plant=False):
        aside.unseen(); SCRATCH.mkdir(parents=True, exist_ok=True)
        self.path = SCRATCH / f"{tag}-{os.getpid()}-{time.time_ns()}.json"
        self.p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HERE / script), "-State", str(self.path),
                                   "-X", "200", "-Y", "200"] + (["-Plant"] if plant else []), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=0x08000000)
        end = time.time() + 25
        while not self.path.exists():
            if time.time() > end or self.p.poll() is not None:
                self.close(); raise RuntimeError("practice window did not open")
            time.sleep(.05)
        time.sleep(.3)
        self.pid = self.p.pid
    def state(self):
        for _ in range(20):
            try: return json.loads(self.path.read_text("utf-8-sig"))
            except Exception: time.sleep(.03)
        raise RuntimeError("no state")
    def close(self):
        self.p.kill(); self.p.wait(5)
        self.path.unlink(missing_ok=True)
