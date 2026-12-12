import json,os,time,urllib.error,urllib.request
# The agent line from Python: line(cmd, wait) -> the answer dict, or {"timeout": True}. Same call as before.
# Line v7 (worker): POST /agent/cmd?wait= sends and waits in one call, GET /agent/result?id=&wait= long-polls one id, and
# answers are kept 15 min by id, so a busy bot can no longer push an answer out before its caller reads it.
# Against the old worker (v6) it falls back to polling /agent/results, so it is safe before and after the deploy.
# A command without "host" goes to the extension's background (build 856+): tabs, reload, close, open, look (never fronts),
# cdp, eval, bg (any chrome.* call); page commands are relayed to {"tab": id | host | "active"} (default: the Kraken tab).
AG=os.environ.get("AGENT_LINE","https://daytrader.gardenbuddystore.workers.dev/agent")
def http(u,b=None,timeout=20): return json.load(urllib.request.urlopen(urllib.request.Request(u,data=b.encode() if b else None,headers={"content-type":"application/json","user-agent":"x"}),timeout=timeout))
def line(cmd,wait=20):
    if os.path.exists('/tmp/quiet') and cmd.get('type') in ('front','look') and not cmd.get('force'): return {'skipped':'quiet'}  # builds <= 855 front the tab on look; drop once 856 is confirmed
    if os.path.exists('/tmp/quiet') and cmd.get('type') == 'click': cmd = {**cmd, 'look': False}
    end=time.time()+wait
    c=http(f"{AG}/cmd?wait={min(wait,25)}",json.dumps(cmd),timeout=min(wait,25)+10)
    if c.get("result"): return c["result"]
    if "result" in c or c.get("timeout"):  # v7 answered "not yet": keep long-polling by id
        while time.time()<end:
            w=max(1,min(25,int(end-time.time())))
            r=http(f"{AG}/result?id={c['id']}&wait={w}",timeout=w+10)
            if r.get("result"): return r["result"]
        return {"timeout":True,"id":c["id"]}
    while time.time()<end:  # v6 worker: poll the last-40 list
        time.sleep(0.5)
        for r in http(f"{AG}/results").get("results",[]):
            if r.get("id")==c["id"]: return r
    return {"timeout":True,"id":c["id"]}
