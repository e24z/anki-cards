import json, sys, urllib.request
URL="http://127.0.0.1:3141/"
H={"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
def rpc(method, params, sid=None, id=1):
    h=dict(H)
    if sid: h["Mcp-Session-Id"]=sid
    body={"jsonrpc":"2.0","method":method,"params":params}
    if id is not None: body["id"]=id
    r=urllib.request.urlopen(urllib.request.Request(URL,json.dumps(body).encode(),h))
    sid=r.headers.get("Mcp-Session-Id",sid)
    txt=r.read().decode()
    out=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith("data:")]
    return (out[-1] if out else txt), sid
_,sid=rpc("initialize",{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"cli","version":"1"}})
rpc("notifications/initialized",{},sid,None)
name=sys.argv[1]; args=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
if name=="LIST":
    res,_=rpc("tools/list",{},sid)
    for t in res["result"]["tools"]: print(t["name"], "|", json.dumps(t["inputSchema"].get("properties",{}))[:300])
else:
    res,_=rpc("tools/call",{"name":name,"arguments":args},sid)
    print(json.dumps(res.get("result",res),indent=1))
