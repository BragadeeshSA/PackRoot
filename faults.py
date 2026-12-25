"""Plants one fault at a time in the contract and checks that the random tests notice it. FORGE: path of forge."""
import subprocess,tempfile,shutil,os,csv
from concurrent.futures import ThreadPoolExecutor
FORGE=os.environ.get('FORGE','forge'); s=open('src/MedicineChain.sol').read()
M=[("Receipt allowed at the deadline","if (block.timestamp >= u.deadline) revert WrongTime();","if (block.timestamp > u.deadline) revert WrongTime();"),
("Return allowed before the deadline","if (block.timestamp < u.deadline) revert WrongTime();",""),
("Any party can receive","if (u.receiver != me) revert NotAllowed();",""),
("Holder not changed on receipt","u.holder = me; u.state = State.Held; units[k] = u;\n        emit Received","u.state = State.Held; units[k] = u;\n        emit Received"),
("Packing list not checked","if (h != root) revert NotOnList();",""),
("List not checked when a carton is opened","if (t[0] != rootOf[from]) revert NotOnList();",""),
("Item can be taken out twice","if (units[k].state != State.None) revert WrongState();\n        units[k] = Unit(","units[k] = Unit("),
("Identifiers shared by all makers","mstore(0, maker) mstore(32, label)","mstore(0, 0) mstore(32, label)"),
("Items taken out are not counted","++p.out; if","if"),
("Opened unit is not closed"," if (p.out == p.size) p.state = State.Empty;",""),
("Batch of a mixed pallet not carried over","it.root == 0 ? Level.Pack : Level.Carton, it.size, it.batch, p.maker","it.root == 0 ? Level.Pack : Level.Carton, it.size, p.batch, p.maker"),
("Recalled unit can go to anyone","if (_barred(u) && no != u.maker) revert NotAllowed();",""),
("Recalled pack can be sold","if (u.holder != m.no || _barred(u)) revert","if (u.holder != m.no) revert"),
("Stop mark ignored","return u.stops != 0 || recalled","return recalled"),
("Stop mark not removed","{ delete stoppedIn[from][k]; --p.stops; }","{ delete stoppedIn[from][k]; }"),
("Pallet stopped without a recall","!recalled[maker][it.batch] || ",""),
("Any participant can recall","if (m.no != maker && m.role != Role.Regulator) revert NotAllowed();\n        if (batch == 0)","if (batch == 0)"),
("Blocked party can act","i.role == Role.None || i.blocked","i.role == Role.None"),
("Goods can be sent to a blocked party","r.role == Role.Regulator || r.blocked","r.role == Role.Regulator")]
def one(x):
    n,a,b=x
    if a: assert s.count(a)==1,(n,s.count(a))
    with tempfile.TemporaryDirectory() as d:
        for q in('src','test'): shutil.copytree(q,d+'/'+q,ignore=shutil.ignore_patterns('Tokens*'))      # the token library is not needed here
        shutil.copy('foundry.toml',d)
        open(d+'/src/MedicineChain.sol','w').write(s.replace(a,b) if a else s)
        r=subprocess.run([FORGE,'test','--root',d,'--match-test','test_reach'],capture_output=True,text=True); t=r.stdout+r.stderr
        res='detected' if '[FAIL' in t else 'passed' if r.returncode==0 else 'ERROR '+t[-300:]; why=[l for l in t.splitlines() if '[FAIL' in l][:1]; return n,res,(why or [''])[0][:70]
with ThreadPoolExecutor(2) as e: o=list(e.map(one,[("(no fault)","","")]+M))
for x in o: print(*x,sep=' | ')
csv.writer(open('results/faults.csv','w')).writerows([('fault','result')]+[x[:2] for x in o])
