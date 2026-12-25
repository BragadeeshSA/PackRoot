"""Moves 5 pallets of 48 cartons of 24 packs (5,760 packs) maker -> distributor -> distributor -> distributor on four Besu nodes and opens them.
Usage: python3 conditions.py d25 d100 n7 long. Every run uses a new network and one unmeasured run of the same design comes first. Each step starts after the previous one is confirmed; signing time is not counted."""
import sys,random; from lib import *
OUT=os.path.dirname(os.path.abspath(__file__))+'/../results/speed.jsonl'; DH=b'\1'*32; Z=b'\0'*32; FAR=4102444800
PAL,CT,PK,B=5,48,24,192; TOT=PAL*CT*PK
def go(c,des,no):
    M,D=c.ac['m'],c.ac['d']; res=[]
    def step(name,tx):
        r=c.run(tx,None,tail=600); assert r['ok']==len(tx),(name,r['ok'],len(tx),r['err']); res.append((name,len(tx),r['span'],r['blocks'],r['gas'],r['bytes']))
    G=[]                     # pallets: label, cartons, packs
    for p in range(PAL): G.append((c.new(),[c.new() for _ in range(CT)],[[c.new() for _ in range(PK)] for _ in range(CT)]))
    own=lambda p,h:M[p] if h==0 else D[(p+h*PAL)%len(D)]
    big=12_000_000
    if des=='flat':
        S=[]
        for p,(l,cs,ps) in enumerate(G):
            a=[x for q in ps for x in q]; S+=[(p,a[i:i+B]) for i in range(0,len(a),B)]
        step('register',[c.tx(M[p],'registerPacks',a,7,DH,gas=big) for p,a in S]); K=[(p,[ukey(no[M[p].addr],x) for x in a]) for p,a in S]
        for h in range(2):
            step('ship%d'%h,[c.tx(own(p,h),'shipMany',k,own(p,h+1).addr,FAR,gas=big) for p,k in K]); step('receive%d'%h,[c.tx(own(p,h+1),'receiveMany',k,gas=big) for p,k in K])
        return res
    if des=='linked':
        step('register',[c.tx(M[p],'registerTop',l,3,CT,7,DH) for p,(l,cs,ps) in enumerate(G)])
        step('pack pallets',[c.tx(M[p],'pack',cs,ukey(no[M[p].addr],l),ukey(no[M[p].addr],l),2,PK,gas=big) for p,(l,cs,ps) in enumerate(G)])
        step('pack cartons',[c.tx(M[p],'pack',ps[i],ukey(no[M[p].addr],cs[i]),ukey(no[M[p].addr],l),1,0,gas=big) for i in range(CT) for p,(l,cs,ps) in enumerate(G)])
    else:
        T=[]
        for l,cs,ps in G:
            r=[tree([leaf(x) for x in q])[-1][0] for q in ps]; T.append((r,tree([leaf(cs[i],r[i],PK) for i in range(CT)])))
        step('register',[c.tx(M[p],'register',l,3,CT,7,T[p][1][-1][0],DH) for p,(l,cs,ps) in enumerate(G)])
    P=[ukey(no[M[p].addr],G[p][0]) for p in range(PAL)]
    for h in range(2):
        step('ship%d'%h,[c.tx(own(p,h),'ship',P[p],own(p,h+1).addr,FAR) for p in range(PAL)]); step('receive%d'%h,[c.tx(own(p,h+1),'receiveUnit',P[p]) for p in range(PAL)])
    if des=='linked':
        step('open pallets',[c.tx(own(p,2),'unpack',P[p],G[p][1],gas=big) for p in range(PAL)])
        step('open cartons',[c.tx(own(p,2),'unpack',ukey(no[M[p].addr],G[p][1][i]),G[p][2][i],gas=big) for i in range(CT) for p in range(PAL)])
    else:
        step('open pallets',[c.tx(own(p,2),'takeOut',P[p],(G[p][1][i],T[p][0][i],PK,7),proof(T[p][1],i)) for i in range(CT) for p in range(PAL)])
        step('open cartons',[c.tx(own(p,2),'openAll',ukey(no[M[p].addr],G[p][1][i]),G[p][2][i],gas=big) for i in range(CT) for p in range(PAL)])
    return res
def mem(): return round(sum(int(l.split()[1]) for q in os.listdir('/proc') if q.isdigit() and os.path.exists('/proc/%s/status'%q) for l in open('/proc/%s/status'%q) if l.startswith('VmRSS'))/1e6,2)
def roots(N):
    """Number of different state roots among the nodes at the lowest common block (1 = all nodes agree)."""
    b=min(int(rpc(u,'eth_blockNumber',[]),16) for u in N.url); return len({rpc(u,'eth_getBlockByNumber',[hex(b),False])['stateRoot'] for u in N.url})
def series(tag,n,delay,reps,rounds=1,heap=700,designs=('flat','linked','tree')):
    for rep in range(reps):
        for des in random.Random(100+rep).sample(list(designs),len(designs)):
            N=Net(n,heap=heap,delay=delay)
            try:
                c=Chain(N,50); no={a.addr:int(rpc(c.u[0],'eth_call',[dict(to=c.c,data='0x'+data('info',a.addr).hex()),'latest'])[-64:],16) for a in c.ac['m']}
                c.warm((20,50,100),6); go(c,des,no); time.sleep(5)
                for q in range(rounds):
                    r=go(c,des,no); op=sum(x[2] for x in r if x[0].startswith('open')); t=sum(x[2] for x in r)
                    row=dict(tag=tag,nodes=n,delay_ms=delay,design=des,rep=rep,round=q,packs=TOT,tx=sum(x[1] for x in r),seconds=t,seconds_closed=t-op,gas=sum(x[4] for x in r),bytes=sum(x[5] for x in r),blocks=sum(x[3] for x in r),steps=r)
                    if q==rounds-1: time.sleep(2); row['roots']=roots(N); row['mem_gb']=mem()
                    open(OUT,'a').write(json.dumps(row)+'\n')
                print(tag,des,rep,round(t,1),round(t-op,1),row['gas'],row['bytes'],'roots',row['roots'],'GB',row['mem_gb'],flush=True)
            finally: N.stop()
if __name__=='__main__':
    OUT=os.path.dirname(os.path.abspath(__file__))+'/../results/conditions.jsonl'
    for w in sys.argv[1:]:
        if w=='try': series('try',4,25,1,designs=('tree',))
        if w=='d25': series('d25',4,25,3)
        if w=='d100': series('d100',4,100,3)
        if w=='n7': series('n7',7,0,3,heap=450)
        if w=='long': series('long',4,0,1,rounds=20,designs=('tree',))
