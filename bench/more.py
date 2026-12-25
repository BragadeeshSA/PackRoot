"""Failure of nodes, highest rate and query time with PackRoot on a running Besu network.
Usage: python3 more.py fault | stop2 | rate4 | rate7 | opening | query     (add the word 'try' for a short trial; its rows go to try_*.jsonl)
Boxes hold 48 cartons of 24 packs. Signing is done before a test and is not counted."""
import sys,random,threading,requests; from lib import *
R=os.path.dirname(os.path.abspath(__file__))+'/../results/'; DH=b'\1'*32; FAR=4102444800; CT,PK=48,24; TRY='try' in sys.argv
def save(name,row):
    with open(R+('try_' if TRY else '')+name+'.jsonl','a') as f: f.write(json.dumps(row)+'\n')
    print(name,{k:v for k,v in row.items() if not k.startswith('sec_')},flush=True)
def height(u): return int(rpc(u,'eth_blockNumber',[]),16)
def quiet(c):
    for _ in range(180):
        n=height(c.u[0]); a=[int(rpc(c.u[0],'eth_getBlockByNumber',[hex(b),False])['timestamp'],16) for b in (n-4,n)]
        if a[1]-a[0]<=5 and time.time()-a[1]<2.5: return
        time.sleep(1)
def must(c,tx,rate=None):
    r=c.run(tx,rate,tail=600); assert r['ok']==len(tx),(r['ok'],len(tx),r['err']); return r
def number(c): return {a.addr:int(rpc(c.u[0],'eth_call',[dict(to=c.c,data='0x'+data('info',a.addr).hex()),'latest'])[-64:],16) for k in 'md' for a in c.ac[k]}
def root(): return os.urandom(32)          # a box that is only moved: the content of its list does not matter for the ledger
def mix(c,no,n):
    """n registrations, n shipments and n receipts of boxes that do not depend on each other; the boxes needed are prepared first."""
    M,D=c.ac['m'],c.ac['d']; mk=lambda:[(c.new(),M[i%len(M)],D[i%len(D)]) for i in range(n)]; A,B=mk(),mk(); K=lambda x:ukey(no[x[1].addr],x[0])
    reg=lambda x:c.tx(x[1],'register',x[0],3,CT,7,root(),DH); shp=lambda x:c.tx(x[1],'ship',K(x),x[2].addr,FAR)
    for f,L in ((reg,A+B),(shp,B)):
        for i in range(0,len(L),2000): must(c,[f(x) for x in L[i:i+2000]],150)
    quiet(c); N=mk(); tx=[]
    for i in range(n): tx+=[reg(N[i]),shp(A[i]),c.tx(B[i][2],'receiveUnit',K(B[i]))]
    return tx
def nodes_equal(c):
    b=min(height(u) for u in c.u); return len({rpc(u,'eth_getBlockByNumber',[hex(b),False])['stateRoot'] for u in c.u})==1
def per_second(tx,r,rate,sec): l=r['lat']; return [st.mean(l[i*rate:(i+1)*rate]) for i in range(sec)]
def fault(rate=48,sec=105,off=30,on=60,reps=3):
    """One of four nodes is stopped without warning after 30 s and started again after 60 s."""
    if TRY: sec,off,on,reps=30,10,20,1
    for rep in range(reps):
        N=Net(4,heap=1200)
        try:
            c=Chain(N,50); no=number(c); c.warm((20,50,100),6); tx=mix(c,no,rate*sec//3); box={}
            def back(): N.p[3]=N.start(3); box['t']=time.time()
            def watch():
                time.sleep(on+.2); back()
                while time.time()-box['t']<120:
                    try:
                        if height(c.u[3])>=height(c.u[0])-1: box['same']=time.time()-box['t']; return
                    except Exception: pass
                    time.sleep(.2)
            threading.Timer(off+.2,lambda:N.kill(3)).start(); w=threading.Thread(target=watch); w.start()
            r=c.run(tx,rate,alive=[0,1,2],tail=200); w.join(); time.sleep(3); l=r['lat']; assert len(l)==len(tx),(len(l),r['err'])
            q=lambda a,b:l[a*rate:b*rate]
            save('fault',dict(rep=rep,sent=len(tx),confirmed=r['ok'],refused=r['errors'],before=st.mean(q(0,off)),during=st.mean(q(off+1,on)),after=st.mean(q(on+25,sec)) if not TRY else None,max_before=max(q(0,off-1)),max_during=max(q(off,on)),max_after=max(q(on,sec)),caught_up_s=box.get('same'),nodes_equal=nodes_equal(c),sec_mean=per_second(tx,r,rate,sec)))
        finally: N.stop()
def stop2(rate=48,sec=60,off=20,on=40,reps=3):
    """Two of four nodes are stopped, which is more than the protocol tolerates. No block is expected until they are back."""
    if TRY: reps=1
    for rep in range(reps):
        N=Net(4,heap=1200)
        try:
            c=Chain(N,50); no=number(c); c.warm((20,50,100),6); tx=mix(c,no,rate*sec//3); h={}
            def go():
                time.sleep(off+.2); N.kill(2); N.kill(3); time.sleep(2); h['a']=height(c.u[0]); time.sleep(on-off-2); h['b']=height(c.u[0]); N.p[2]=N.start(2); N.p[3]=N.start(3); t=time.time()
                while time.time()-t<200:
                    if height(c.u[0])>h['b']: h['resume']=time.time()-t; return
                    time.sleep(.2)
            w=threading.Thread(target=go); w.start(); r=c.run(tx,rate,alive=[0,1],tail=300); w.join(); time.sleep(5)
            save('stop2',dict(rep=rep,sent=len(tx),confirmed=r['ok'],refused=r['errors'],blocks_while_stopped=h['b']-h['a'],resume_s=h.get('resume'),max_delay=max(r['lat']),nodes_equal=nodes_equal(c)))
        finally: N.stop()
def rate(nodes,sec=20,reps=3):
    """Registration, shipment and receipt of boxes at a fixed sending rate."""
    rates=[60,120,240,360,480] if nodes==4 else [60,120,240]
    if TRY: rates,reps,sec=[60,240],1,8
    N=Net(nodes,heap=1500 if nodes==4 else 1000)
    try:
        c=Chain(N,100); no=number(c); c.warm((20,50,100,200) if nodes==4 else (20,50,100),6)
        for rep in range(reps):
            for x in random.Random(rep).sample(rates,len(rates)):
                tx=mix(c,no,x*sec//3); r=c.run(tx,x,tail=300); l=sorted(r['lat']); save('rate',dict(nodes=nodes,rate=x,rep=rep,sent=len(tx),confirmed=r['ok'],refused=r['errors'],sending_s=r['sent_s'],seconds=r['span'],per_s=r['ok']/r['span'],mean=st.mean(l),median=l[len(l)//2],p95=l[int(.95*len(l))],max=l[-1],blocks=r['blocks'],gas=r['gas'])); quiet(c)
        assert nodes_equal(c)
    finally: N.stop()
def opening(sec=20,reps=3):
    """Opening of complete cartons of 24 packs at a fixed sending rate (four nodes). Cartons are registered directly."""
    rates=[10,20,40,60,80]
    if TRY: rates,reps,sec=[5,20],1,8
    N=Net(4,heap=1500)
    try:
        c=Chain(N,100); no=number(c); c.warm((20,50,100,200),6); M=c.ac['m']
        for rep in range(reps+1):          # the first round is not saved
            for x in random.Random(rep).sample(rates,len(rates)):
                L=[(c.new(),M[i%100],[c.new() for _ in range(PK)]) for i in range(x*sec)]; must(c,[c.tx(m,'register',l,2,PK,7,tree([leaf(p) for p in q])[-1][0],DH) for l,m,q in L],150); quiet(c)
                tx=[c.tx(m,'openAll',ukey(no[m.addr],l),q,gas=2_000_000) for l,m,q in L]; r=c.run(tx,x,tail=300); l=sorted(r['lat'])
                if rep: save('opening',dict(rate=x,rep=rep-1,sent=len(tx),confirmed=r['ok'],refused=r['errors'],seconds=r['span'],cartons_per_s=r['ok']/r['span'],packs_per_s=PK*r['ok']/r['span'],mean=st.mean(l),p95=l[int(.95*len(l))],max=l[-1],gas=r['gas']))
                quiet(c)
        assert nodes_equal(c)
    finally: N.stop()
def query(reps=100):
    """Trace of one pack (its own events, then those of its carton and box) and present holders of all packs taken out of a box."""
    N=Net(4,heap=1800)
    try:
        c=Chain(N,50); no=number(c); c.warm((20,50,100),6); M,D=c.ac['m'],c.ac['d']; S=requests.Session(); url=c.u[0]; big=12_000_000
        def logs(t): return S.post(url,json=dict(jsonrpc='2.0',id=1,method='eth_getLogs',params=[dict(fromBlock='0x0',toBlock='latest',address=c.c,topics=t)])).json()['result']
        pos=lambda x:(int(x['blockNumber'],16),int(x['logIndex'],16))
        def trace(k):
            out=[]; u='0x'+k.hex(); end=(1<<60,0)
            while u:
                a=[x for x in logs([None,u]) if pos(x)<=end]; out=a+out; t=[x for x in a if x['topics'][0]==EV['TakenOut']]; u=t[0]['topics'][2] if t else None
                if t: end=pos(t[0])
            return out
        def holders(k):
            cs=[x['topics'][1] for x in logs([EV['TakenOut'],None,'0x'+k.hex()])]; ps=[x['topics'][1][2:] for x in logs([EV['TakenOut'],None,cs])] if cs else []
            z=[]
            for i in range(0,len(ps),500): z+=S.post(url,json=[dict(jsonrpc='2.0',id=j,method='eth_call',params=[dict(to=c.c,data='0x'+data('getUnit',bytes.fromhex(p)).hex()),'latest']) for j,p in enumerate(ps[i:i+500])]).json()
            return [x['result'][26:66] for x in z]
        def timed(f,x):
            f(x); q=[]
            for _ in range(reps): t=time.perf_counter(); f(x); q.append((time.perf_counter()-t)*1000)
            q.sort(); return dict(median_ms=q[reps//2],p95_ms=q[int(.95*reps)],max_ms=q[-1])
        def moved(k,m,h):
            P=[m]+[D[(7*h+i)%50] for i in range(h)]
            for i in range(h): c.one(P[i],'ship',k,P[i+1].addr,FAR); c.one(P[i+1],'receiveUnit',k)
            return P[-1]
        tr=[]; rc=[]
        for h in (1,3,5):
            m=M[h]; x=c.new(); c.one(m,'register',x,1,0,7,b'\0'*32,DH); k=ukey(no[m.addr],x); moved(k,m,h); assert len(trace(k))==1+2*h; tr.append((h,'single record',k))
            l,cs,ps=c.new(),[c.new() for _ in range(CT)],[[c.new() for _ in range(PK)] for _ in range(CT)]; r=[tree([leaf(p) for p in q])[-1][0] for q in ps]; T=tree([leaf(cs[i],r[i],PK) for i in range(CT)])
            c.one(m,'register',l,3,CT,7,T[-1][0],DH); b=ukey(no[m.addr],l); a=moved(b,m,h); n={1:4,3:16,5:CT}[h]
            must(c,[c.tx(a,'takeOut',b,(cs[i],r[i],PK,7),proof(T,i)) for i in range(n)]); must(c,[c.tx(a,'openAll',ukey(no[m.addr],cs[i]),ps[i],gas=big) for i in range(n)])
            to=[D[(20+i)%50] for i in range(n)]; ks=[[ukey(no[m.addr],p) for p in ps[i]] for i in range(n)]      # every carton's packs go to another partner
            must(c,[c.tx(a,'shipMany',ks[i],to[i].addr,FAR,gas=big) for i in range(n) if to[i] is not a]); must(c,[c.tx(to[i],'receiveMany',ks[i],gas=big) for i in range(n) if to[i] is not a])
            k=ks[1][5]; e=trace(k); assert len(e)==1+2*h+2+2,(len(e),h); tr.append((h,'PackRoot, from a box',k))
            z=holders(b); assert len(z)==n*PK and sorted(z)==sorted(to[i].addr[2:].lower() for i in range(n) for _ in range(PK)); rc.append((n*PK,b))
        for extra in ((0,4) if TRY else (0,500)):
            for i in range(0,extra,50): must(c,[c.tx(M[j%50],'registerPacks',[c.new() for _ in range(192)],8,DH,gas=big) for j in range(i,min(i+50,extra))]); quiet(c)
            ev=len(logs([])); bl=height(url)
            for h,d,k in tr: save('query',dict(kind='trace',events=ev,blocks=bl,handovers=h,record=d,found=len(trace(k)),**timed(trace,k)))
            for n,b in rc: save('query',dict(kind='holders',events=ev,blocks=bl,packs=n,**timed(holders,b)))
    finally: N.stop()
if __name__=='__main__':
    for p in sys.argv[1:]:
        if p=='try': continue
        t=time.time(); (rate(int(p[4:])) if p.startswith('rate') else dict(fault=fault,stop2=stop2,opening=opening,query=query)[p]()); print(p,'finished in',round(time.time()-t),'s',flush=True)
