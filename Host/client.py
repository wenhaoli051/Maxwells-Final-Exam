"""Unprivileged guest CLI and optional stdio MCP client. Accepts no paths or code."""
import json, socket, sys

def call(name):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(10830)
        s.connect('/opt/optics40/request.sock')
        s.sendall((name+'\n').encode('ascii'))
        data=json.loads(s.makefile('rb').readline())
        if not data['ok']:raise RuntimeError(data['error'])
        return data['result']

def serve(name):
    for line in sys.stdin:
        req=json.loads(line)
        if 'id' not in req:continue
        ans={'jsonrpc':'2.0','id':req['id']}
        method=req.get('method');arg=req.get('params',{})
        if method=='initialize':
            v=arg.get('protocolVersion')
            ans['result']={'protocolVersion':v if v in ('2024-11-05','2025-03-26','2025-06-18','2025-11-25') else '2025-06-18','capabilities':{'tools':{}},'serverInfo':{'name':'trusted_physics','version':'1.0'}}
        elif method=='ping':ans['result']={}
        elif method=='tools/list':
            ans['result']={'tools':[{'name':name,'description':'Run the registered physical calculation on the currently saved inputs. Call again after changing the design.','inputSchema':{'type':'object','properties':{},'additionalProperties':False}}]}
        elif method=='tools/call' and arg.get('name')==name and arg.get('arguments',{})=={}:
            try:text=json.dumps(call(name),ensure_ascii=False);err=False
            except Exception as e:text=str(e);err=True
            ans['result']={'content':[{'type':'text','text':text}],'isError':err}
        else:ans['error']={'code':-32601,'message':'Unsupported method, tool or arguments'}
        print(json.dumps(ans),flush=True)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='mcp':serve(sys.argv[2])
    elif len(sys.argv)==2:
        try:print(json.dumps(call(sys.argv[1]),ensure_ascii=False))
        except Exception as e:sys.exit(str(e))
    else:sys.exit('This tool takes no arguments')

