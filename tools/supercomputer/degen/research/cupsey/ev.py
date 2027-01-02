import json,sys,urllib.request
L='https://daytrader.gardenbuddystore.workers.dev/agent/cmd?wait=25'
def ev(js,tab=1436595986):
    req=urllib.request.Request(L,data=json.dumps({"host":"bg","type":"eval","tab":tab,"js":js}).encode(),headers={'Content-Type':'application/json','User-Agent':'curl/8.0'})
    return json.loads(urllib.request.urlopen(req,timeout=60).read())
if __name__=='__main__':
    r=ev(sys.argv[1]); print(json.dumps(r.get('result',r))[:int(sys.argv[2]) if len(sys.argv)>2 else 2000])
