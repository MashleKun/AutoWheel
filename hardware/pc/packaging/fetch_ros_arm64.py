#!/usr/bin/env python3
"""Retrieve the pinned linux/arm64 OCI layers, check every SHA-256, do not install."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import urllib.request as http
import time, hashlib, json, sys
cache = Path(sys.argv[1])
cache.mkdir(exist_ok=True, parents=True)
manifest=json.loads(Path(sys.argv[2]).read_text())
assert manifest["platform"]=="linux/arm64"
def fetch(x):
    digest=x["digest"]
    assert digest.startswith("sha256:") and len(digest)==71
    p=cache/digest[7:]
    for retry in range(4):
        try:
            if not p.exists():
                tok=json.load(http.urlopen('https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/ros:pull',timeout=25))['token']
                request=http.Request("https://registry-1.docker.io/v2/library/ros/blobs/"+digest,headers={"Authorization":"Bearer "+tok})
                tmp=p.with_suffix(".part")
                with http.urlopen(request,timeout=55) as data,tmp.open("wb") as f:
                    while chunk:=data.read(256*1024): f.write(chunk)
                if tmp.stat().st_size!=x["size"] or hashlib.sha256(tmp.read_bytes()).hexdigest()!=p.name: raise ValueError("bad blob")
                tmp.replace(p)
            if p.stat().st_size!=x["size"] or hashlib.sha256(p.read_bytes()).hexdigest()!=p.name: raise ValueError("cache mismatch")
            print("OK",p.name[:12],p.stat().st_size,flush=True)
            return
        except Exception as e:
            print("retry",retry,p.name[:10],type(e).__name__,getattr(e,"code",None),flush=True)
            time.sleep(1+2*retry)
    raise RuntimeError("Blob not available "+digest)
with ThreadPoolExecutor(5) as pool:
    list(pool.map(fetch, [manifest["config"]]+manifest["layers"]))
cfg=json.loads((cache/manifest['config']['digest'][7:]).read_bytes())
assert cfg["architecture"]=="arm64" and cfg["os"]=="linux"
print("ARM64 verified",cfg["config"]["Env"])
