"""Summarize observations, never estimate stopping distance from a command."""
from pathlib import Path
from collections import Counter
import csv, json, argparse, math

def summarize(src):
    last, pending, delays = {}, None, []
    faults = Counter()
    stations = Counter()
    unpaired = 0
    peak = 0
    with open(src,encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            reason = r["reason"]
            t = float(r["time_s"])
            if reason and reason != last.get("reason"):
                faults[reason] += 1
            if r["event"] == "ground" and reason.startswith(("drop_", "tof_")):
                if pending is not None: unpaired += 1
                pending = t if r["mode"] in ("web","nav") and (
                    float(r["v"] or 0) or float(r["w"] or 0)) else None
            if r["event"] == "status" and pending is not None:
                if t - pending > 1.0:
                    unpaired += 1
                    pending = None
                elif r["state"]=="stop" and float(r["v"])==0 and float(r["w"])==0:
                    delays.append(round(1000*(t-pending),2))
                    pending = None
            if r["phase"]!=last.get("phase") and r["phase"] in ("arrived","cancelled","rejected"):
                stations[r["phase"]]+=1
            peak = max(peak,abs(float(r["v"] or 0)))
            last=r
    return dict(file=Path(src).name,profile=last.get("profile"),duration_s=last.get("time_s"),
                peak_command_mps=peak,reason_transitions=dict(faults),station_events=dict(stations),
                observed_ground_to_zero_status_ms=delays,unmatched=unpaired+int(pending is not None),
                note="Logger arrival order only. Cold starts included. No physical braking measurement.")

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("csv",nargs="+")
    for src in p.parse_args().csv:
        print(json.dumps(summarize(src),ensure_ascii=False,indent=2))
