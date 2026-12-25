"""Savings of PackRoot for the real shipments. Usage: python3 real_shipments.py shipment_summary.json   (output: results/real_shipments.csv, results/closed_share.csv)
Assumptions, chosen so that the saving is not overstated: every carton is registered on its own (no outer box); every carton is opened completely
in the end; both designs need the same number of calls per shipment; packs that do not fill a carton are handled singly.
'late': cartons are opened as late as the shipment sizes allow. 'early': every carton is opened one handover earlier than that."""
import sys,os,json,csv
from collections import defaultdict
W=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'results'); J=json.load(open(sys.argv[1])); m=json.load(open(W+'/model.json')); L=m['L']; Z=J['sizes']; nz=len(Z)
aR,bR=L['flat_register']; aM=L['flat_ship'][0]+L['flat_receive'][0]; bM=L['flat_ship'][1]+L['flat_receive'][1]; aO,bO=L['tree_open']; g=m['RG']
PR=[p for p in J['products'] if p['paths']>0]; F=defaultdict(float); G=defaultdict(lambda:[0.0]*nz); U=defaultdict(float); C=defaultdict(lambda:[0.0]*nz); per={}
for p in PR:
    ub=defaultdict(float)
    for k,v in p['units_by_shipment_size'].items(): ub[k.split('|')[2]]+=v
    cp={b:max(p['shipment_sizes'].get(b,0),u/192)/u if u>0 else 0 for b,u in ub.items()}; fx=defaultdict(float)
    for k,v in p['units_by_shipment_size'].items(): fx[int(k.split('|')[0])]+=v*cp[k.split('|')[2]]*aM
    pf=0; pg={c:[0.0]*nz for c in('late','early')}
    for n in {int(k.split('|')[0]) for k in p['units']}:
        u=p['units']['%d|1'%n]; f=u*(bR+aR/192)+n*u*bM+fx[n]; F[n]+=f; pf+=f; U[n]+=u; c0=[p['closed']['%d|%d'%(n,i)] for i in range(1,n+1)]
        for i in range(n):
            for j in range(nz): C[n,i+1][j]+=c0[i][j]
        for case in ('late','early'):
            c=c0 if case=='late' else c0[1:]+[[0.0]*nz]
            for j,k in enumerate(Z):
                x=(u-c[0][j])*(bR+aR/192)+c[0][j]/k*(g+aO)+c[0][j]*bO+sum(c[i][j]/k*bM+(u-c[i][j])*bM for i in range(n))+fx[n]; G[n,case][j]+=x; pg[case][j]+=x
    per[p['name']]=(pf,pg)
T=sum(U.values()); row=[]
for case in ('late','early'):
    for lab,ns in [('all',list(U))]+[(str(n),[n]) for n in range(1,6)]:
        f=sum(F[n] for n in ns); row.append([case,lab,round(100*sum(U[n] for n in ns)/T,2)]+[round(100*(1-sum(G[n,case][j] for n in ns)/f),2) for j in range(nz)])
    med=[sorted(100*(1-pg[case][j]/pf) for pf,pg in per.values() if pf>0) for j in range(nz)]; row.append([case,'median product','']+[round(x[len(x)//2],2) for x in med])
csv.writer(open(W+'/real_shipments.csv','w')).writerows([['case','handovers','share_of_packs%']+['carton_%d'%z for z in Z]]+row)
csv.writer(open(W+'/closed_share.csv','w')).writerows([['handovers','position']+['carton_%d'%z for z in Z]]+[[n,i]+[round(100*x/U[n],2) for x in C[n,i]] for n,i in sorted(C) if n<7])
print(len(PR),'products,',sum(p['paths'] for p in PR),'paths,',sum(p['shipments'] for p in PR),'shipments,',round(T),'packs')
for r in row: print(r[:3],dict(zip(Z,r[3:])))
