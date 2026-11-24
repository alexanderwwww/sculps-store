import json,sys,time,urllib.request
AG="https://daytrader.gardenbuddystore.workers.dev/agent"
def http(u,b=None): return json.load(urllib.request.urlopen(urllib.request.Request(u,data=b.encode() if b else None,headers={"content-type":"application/json","user-agent":"x"}),timeout=20))
def line(cmd,wait=20):
    import os
    if os.path.exists('/tmp/quiet') and cmd.get('type') in ('front','look'): return {'skipped':'quiet'}  # QUIET: Alex watches full screen, never change tabs
    if os.path.exists('/tmp/quiet') and cmd.get('type') == 'click': cmd = {**cmd, 'look': False}  # a failed click screenshots, and a screenshot fronts the tab (24 Nov)
    c=http(f"{AG}/cmd",json.dumps(cmd))
    for _ in range(wait*2):
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results",[]):
            if r.get("id")==c["id"]: return r
    return {"timeout":True}
