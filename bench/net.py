"""Starts and stops a local Besu network with QBFT. Test network only."""
import subprocess,os,json,shutil,time,requests,signal
T=os.environ.get('TOOLS',os.path.expanduser('~/tools')); BESU=T+'/besu-26.12.0/bin/besu'
class Net:
    def __init__(s,n,d='/tmp/net',heap=900,delay=0,mbit=100):
        """delay: one-way delay in ms between every two nodes, added by relay.c (compiled to /tmp/relay)."""
        s.n=n; s.d=d; s.p=[]; shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
        env={k:v for k,v in os.environ.items() if 'JAVA' not in k}; env['JAVA_HOME']=T+'/jre'; env['BESU_OPTS']='-Xmx%dm -XX:+UseSerialGC -XX:MaxDirectMemorySize=128m'%heap; env['MALLOC_ARENA_MAX']='2'; s.env=env
        cfg={"genesis":{"config":{"chainId":1337,"berlinBlock":0,"londonBlock":0,"shanghaiTime":0,"zeroBaseFee":True,"qbft":{"blockperiodseconds":1,"epochlength":30000,"requesttimeoutseconds":4}},"nonce":"0x0","timestamp":"0x0","gasLimit":"0x1dcd6500","difficulty":"0x1","mixHash":"0x63746963616c2062797a616e74696e65206661756c7420746f6c6572616e6365","coinbase":"0x"+"0"*40,"alloc":{}},"blockchain":{"nodes":{"generate":True,"count":n}}}
        json.dump(cfg,open(d+'/c.json','w')); r=subprocess.run([BESU,'operator','generate-blockchain-config','--config-file='+d+'/c.json','--to='+d+'/net','--private-key-file-name=key'],env=env,capture_output=True,text=True); assert r.returncode==0,r.stderr
        en=[]
        for i,k in enumerate(sorted(os.listdir(d+'/net/keys'))):
            os.makedirs(f'{d}/n{i}'); [shutil.copy(f'{d}/net/keys/{k}/{f}',f'{d}/n{i}/') for f in('key','key.pub')]
            en.append(f"enode://{open(f'{d}/n{i}/key.pub').read().strip()[2:]}@127.0.0.1:{30303+i}")
        s.relay=None; port=lambda i,j: 41000+20*i+j
        for i in range(n): json.dump([e.replace(f':{30303+j}',f':{port(i,j)}') if delay and j!=i else e for j,e in enumerate(en)],open(f'{d}/n{i}/static-nodes.json','w'))
        if delay: s.relay=subprocess.Popen(['/tmp/relay',str(delay),str(mbit)]+[f'{port(i,j)}:{30303+j}' for i in range(n) for j in range(n) if i!=j])
        for i in range(n): s.p.append(s.start(i))
        s.url=[f'http://127.0.0.1:{8545+i}' for i in range(n)]
        t=time.time()
        while time.time()-t<150:
            try:
                if all(int(rpc(u,'net_peerCount',[]),16)==n-1 for u in s.url) and int(rpc(s.url[0],'eth_blockNumber',[]),16)>3 and all(rpc(u,'eth_syncing',[]) is False for u in s.url): return
            except Exception: pass
            time.sleep(1)
        s.stop(); raise RuntimeError('network did not start: '+open(d+'/n0.log').read()[-800:])
    def start(s,i):
        return subprocess.Popen([BESU,f'--data-path={s.d}/n{i}',f'--genesis-file={s.d}/net/genesis.json',f'--p2p-port={30303+i}','--p2p-host=127.0.0.1','--discovery-enabled=false','--rpc-http-enabled',f'--rpc-http-port={8545+i}','--rpc-http-api=ETH,NET,QBFT,WEB3','--rpc-http-max-active-connections=400','--rpc-max-logs-range=0','--min-gas-price=0','--tx-pool=sequenced','--tx-pool-max-size=60000','--tx-pool-limit-by-account-percentage=1','--sync-min-peers=1','--logging=WARN'],env=s.env,stdout=open(f'{s.d}/n{i}.log','w'),stderr=subprocess.STDOUT,preexec_fn=os.setsid)
    def kill(s,i): os.killpg(s.p[i].pid,signal.SIGKILL); s.p[i].wait()
    def stop(s):
        if s.relay: s.relay.kill(); s.relay.wait(); s.relay=None
        for p in s.p:
            try: os.killpg(p.pid,signal.SIGKILL); p.wait()
            except ProcessLookupError: pass
def rpc(u,m,p):
    r=requests.post(u,json={'jsonrpc':'2.0','id':1,'method':m,'params':p},timeout=120).json()
    if 'error' in r: raise RuntimeError(r['error'])
    return r['result']
