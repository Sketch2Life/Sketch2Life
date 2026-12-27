import numpy as np, warnings, pickle, os
warnings.filterwarnings("ignore")
from clus15 import *
from scipy.ndimage import binary_fill_holes
def cached_clusters(nm,mask,lab,strokes,k):
    f=f"cache_{nm}_{k}.pkl"
    if os.path.exists(f): return pickle.load(open(f,"rb"))
    g,cen,ln=clusters(mask,lab,strokes,k);cid={s:i for i,gg in enumerate(g) for s in gg}
    pickle.dump(cid,open(f,"wb"));return cid
def connected_order(seq,pts,lab,mask,near=30):
    rank={s:i for i,s in enumerate(seq)};out=[seq[0]];drawn=pts[seq[0]];left=set(seq[1:])
    cm={s:(lab==s) for s in seq};cur=cm[seq[0]].copy()
    cen={s:pts[s].mean(0) for s in seq}
    while left:
        d=ndi.binary_closing(dilation(cur,disk(3)),structure=disk(18));inner=binary_fill_holes(d)&~dilation(cur,disk(3))
        cand=[s for s in left if cdist(pts[s],drawn).min()<=near]
        ins=[s for s in left if inner[int(cen[s][1]),int(cen[s][0])]]
        if ins: nx=min(ins,key=lambda s:rank[s])
        elif cand: nx=min(cand,key=lambda s:rank[s])
        else: nx=min(left,key=lambda s:cdist(pts[s],drawn).min())
        out.append(nx);left.remove(nx);drawn=np.vstack([drawn,pts[nx]]);cur|=cm[nx]
    return out
def closure_prefix(seq,lab,mask,minarea=0.035,maxfrac=0.4):
    H,W=mask.shape;cur=np.zeros(mask.shape,bool)
    for i,s in enumerate(seq):
        cur|=lab==s
        if i<2: continue
        d=dilation(cur,disk(3));gain=(binary_fill_holes(d)&~d).sum()/(H*W)
        if gain>=minarea: return i+1
        if i>len(seq)*maxfrac: break
    return max(3,len(seq)//10)
def make_steps(nm,mask,lab,strokes):
    size={s:int((lab==s).sum()) for s in strokes}
    minlen=12 if len(strokes)<=60 else 28
    strokes=[s for s in strokes if size[s]>=minlen]
    n=len(strokes);K=10
    seq0,_=sequence(mask,lab,strokes)
    pts={}
    for s in strokes:
        ys,xs=np.where(lab==s);pts[s]=np.c_[xs,ys][::4]
    seq=connected_order(seq0,pts,lab,mask)
    cid=cached_clusters(nm,mask,lab,strokes,min(n,2*K))
    cid={s:cid.get(s,-1-s) for s in seq}
    cum=np.cumsum([size[s] for s in seq]);tot=cum[-1]
    cands=[i for i in range(1,len(seq)) if cid[seq[i]]!=cid[seq[i-1]]]
    c1=closure_prefix(seq,lab,mask)
    c1=min(14,min([c for c in cands if c>=c1] or [c1]))
    cuts=[c1];rest=tot-cum[c1-1]
    for k in range(1,K-1):
        target=cum[c1-1]+rest*k/(K-1)
        ideal=int(np.searchsorted(cum,target))+1
        pool=[c for c in cands if c>cuts[-1] and abs(c-ideal)<=max(2,len(seq)/K*0.35)]
        c=min(pool,key=lambda c:abs(c-ideal)) if pool else ideal
        if c<=cuts[-1]: c=cuts[-1]+1
        cuts.append(min(c,len(seq)-(K-1-k)))
    e=[0]+cuts+[len(seq)]
    return [seq[e[i]:e[i+1]] for i in range(len(e)-1) if e[i]<e[i+1]],pts
def floating(steps,pts,near=22):
    drawn=None;bad=0;tot=0
    for g in steps:
        for s in g:
            if drawn is not None:
                tot+=1
                if cdist(pts[s],drawn).min()>near: bad+=1
        drawn=np.vstack([pts[s] for gg in steps[:steps.index(g)+1] for s in gg])
    return bad,tot
if __name__=="__main__":
    rows=[];S=200
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        steps,pts=make_steps(nm,mask,lab,strokes)
        b,t=floating(steps,pts)
        print(f"{nm:11s} n={len(strokes):3d} steps={len(steps)} sizes={[len(s) for s in steps]} floating={b}/{t}",flush=True)
        sheet=Image.new("RGB",(S*10,S),"white");seen=np.zeros(mask.shape,bool)
        for k,gg in enumerate(steps):
            new=np.zeros(mask.shape,bool)
            for s in gg:new|=lab==s
            new=dilation(new,disk(2));old=dilation(seen,disk(2))
            o=np.full(mask.shape+(3,),255,"uint8");o[old]=(40,32,50);o[new]=(230,57,70)
            sheet.paste(Image.fromarray(o).resize((S,S)),(k*S,0));seen|=new
        rows.append(sheet)
    for pg in range(3):
        page=Image.new("RGB",(S*10,S*5),"white")
        for i in range(5): page.paste(rows[pg*5+i],(0,i*S))
        page.save(f"final6_{pg+1}.png")
    print("DONE",flush=True)
