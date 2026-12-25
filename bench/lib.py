import json,os,time,asyncio,aiohttp,hashlib,statistics as st
from eth_account import Account
from eth_abi import encode
from eth_utils import keccak,to_checksum_address
from net import Net,rpc
C=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/contract.json'))
def ty(i): return '('+','.join(map(ty,i['components']))+')'+i['type'][5:] if i['type'].startswith('tuple') else i['type']
F={f['name']:(keccak(text=f['name']+'('+','.join(map(ty,f['inputs']))+')')[:4],[ty(i) for i in f['inputs']]) for f in C['abi'] if f['type']=='function'}
EV={f['name']:'0x'+keccak(text=f['name']+'('+','.join(map(ty,f['inputs']))+')').hex() for f in C['abi'] if f['type']=='event'}
def data(fn,*a): s,t=F[fn]; return s+encode(t,a)
def key(i): return hashlib.sha256(b'test-only-%d'%i).digest()
class Acct:
    def __init__(s,i): s.k=key(i); s.a=Account.from_key(s.k); s.addr=s.a.address; s.n=0; s.i=i
    def sign(s,to,d,gas=400000):
        t=dict(nonce=s.n,gasPrice=0,gas=gas,to=to if to else b'',value=0,data=d,chainId=1337); s.n+=1
        r=s.a.sign_transaction(t); return '0x'+r.raw_transaction.hex().removeprefix('0x'),'0x'+r.hash.hex().removeprefix('0x')
def wait(u,h,t=60):
    e=time.time()+t
    while time.time()<e:
        r=rpc(u,'eth_getTransactionReceipt',[h])
        if r: return r
        time.sleep(.1)
    raise RuntimeError('no receipt')
def leaf(x,root=b'\0'*32,size=0,batch=7): return keccak(keccak(encode(['bytes32','bytes32','uint16','uint48'],[x,root,size,batch])))
def ukey(no,x): return keccak(encode(['uint32','bytes32'],[no,x]))
def pair(a,b): return keccak(encode(['bytes32','bytes32'],[min(a,b),max(a,b)]))
def tree(L):
    lv=[list(L)]          # L: leaves
    while len(lv[-1])>1: a=lv[-1]; lv.append([pair(a[i],a[i+1]) if i+1<len(a) else a[i] for i in range(0,len(a),2)])
    return lv
def proof(lv,i):
    p=[]
    for a in lv[:-1]:
        if i^1<len(a): p.append(a[i^1])
        i//=2
    return p
class Chain:
    ROLES=dict(m=1,t=2,d=3,r=4,g=5)
    def __init__(s,net,per=100):
        s.net=net; s.u=net.url; s.adm=Acct(0); s.uid=0
        raw,h=s.adm.sign(None,bytes.fromhex(C['bin'][2:]),12000000); rpc(s.u[0],'eth_sendRawTransaction',[raw]); r=wait(s.u[0],h); s.c=to_checksum_address(r['contractAddress']); s.deploy_gas=int(r['gasUsed'],16)
        s.ac={k:[Acct(10000*v+i) for i in range(per if k!='g' else 1)] for k,v in s.ROLES.items()}
        for k,v in s.ROLES.items():
            raw,h=s.adm.sign(s.c,data('setParticipants',[a.addr for a in s.ac[k]],v),12000000); rpc(s.u[0],'eth_sendRawTransaction',[raw]); assert wait(s.u[0],h)['status']=='0x1'
    def warm(s,rounds=(20,50,100,200),sec=8):
        """Unmeasured load so that the Java nodes compile their code first."""
        M=s.ac['m']
        for r in rounds:
            tx=[s.tx(M[i%len(M)],'register',s.new(),1,0,7,b'\0'*32,b'\1'*32) for i in range(r*sec)]; q=s.run(tx,r)
            assert q['confirmed']==len(tx),q['err']
        return q
    def new(s): s.uid+=1; return keccak(b'unit%d'%s.uid)
    def tx(s,a,fn,*x,gas=400000): return (a.i%len(s.u),)+a.sign(s.c,data(fn,*x),gas)
    def one(s,a,fn,*x,gas=400000):
        _,raw,h=s.tx(a,fn,*x,gas=gas); rpc(s.u[0],'eth_sendRawTransaction',[raw]); r=wait(s.u[0],h); assert r['status']=='0x1',fn; return r
    def run(s,txs,rate=None,alive=None,tail=90):
        """Sends txs at a fixed rate (or as fast as possible); returns latency list, reverted, start and end times."""
        return asyncio.run(s._run(txs,rate,alive or list(range(len(s.u))),tail))
    async def _run(s,txs,rate,alive,tail):
        sent={}; done={}; q0=s.u[alive[0]]; stop=[False]; err=[0]
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=300)) as S:
            async def post(u,p):
                async with S.post(u,json=p) as r: return await r.json(content_type=None)
            async def watch():
                b=int((await post(q0,dict(jsonrpc='2.0',id=1,method='eth_blockNumber',params=[])))['result'],16)+1
                while not stop[0]:
                    r=(await post(q0,dict(jsonrpc='2.0',id=1,method='eth_getBlockByNumber',params=[hex(b),False]))).get('result')
                    if r:
                        t=time.time(); b+=1
                        for h in r['transactions']: done[h]=(t,b-1)
                        if len(done)>=len(txs) and all(x[2] in done for x in txs): return
                    else: await asyncio.sleep(.05)
            w=asyncio.create_task(watch()); await asyncio.sleep(.2); t0=time.time()
            async def send(x):
                sent[x[2]]=time.time(); n=x[0] if x[0] in alive else alive[x[0]%len(alive)]
                for k in range(20):      # a client tries the next node when one refuses
                    r=await post(s.u[alive[(alive.index(n)+k)%len(alive)]],dict(jsonrpc='2.0',id=1,method='eth_sendRawTransaction',params=[x[1]]))
                    if 'error' not in r or 'nown transaction' in r['error']['message']: break
                    err[0]+=1; err.append(r['error']); await asyncio.sleep(.3)
            sem=asyncio.Semaphore(200); J=[]
            async def lim(x):
                async with sem: await send(x)
            for i,x in enumerate(txs):
                if rate:
                    dt=t0+i/rate-time.time()
                    if dt>0: await asyncio.sleep(dt)
                    J.append(asyncio.create_task(send(x)))
                else: J.append(asyncio.create_task(lim(x)))
            await asyncio.gather(*J); t1=time.time()
            try: await asyncio.wait_for(w,tail)
            except asyncio.TimeoutError: pass
            stop[0]=True
            H=[x[2] for x in txs if x[2] in done]; bl=sorted({done[h][1] for h in H}); ok=0; gas=0; last=0
            for b in bl:
                r=(await post(q0,dict(jsonrpc='2.0',id=1,method='eth_getBlockReceipts',params=[hex(b)])))['result']; ok+=sum(1 for z in r if z['status']=='0x1' and z['transactionHash'] in done); gas+=sum(int(z['gasUsed'],16) for z in r if z['transactionHash'] in done)
            lat=[done[h][0]-sent[h] for h in H]; end=max(done[h][0] for h in H)
            return dict(n=len(txs),sent_s=t1-t0,confirmed=len(H),ok=ok,errors=err[0],err=err[1:2],lat=lat,span=end-t0,blocks=len(bl),gas=gas,bytes=sum(len(x[1])//2-1 for x in txs))
