import numpy as np, warnings
warnings.filterwarnings("ignore")
from PIL import Image
from skimage.morphology import dilation, disk
from scipy import ndimage as ndi
from clean15 import *
def sequence(mask,lab,strokes):
    H,W=mask.shape
    reg,m=ndi.label(~mask)
    border=set(np.unique(np.r_[reg[0],reg[-1],reg[:,0],reg[:,-1]]))
    areas=ndi.sum(np.ones_like(reg),reg,range(1,m+1))
    R=[i for i in range(1,m+1) if i not in border and areas[i-1]>=700]
    cen={};ext={};touch={}
    for s in strokes:
        sm=lab==s;ys,xs=np.where(sm);cen[s]=np.array([xs.mean(),ys.mean()]);ext[s]=max(np.ptp(xs),np.ptp(ys))
        ring=dilation(sm,disk(17))&~mask;u,c=np.unique(reg[ring],return_counts=True)
        touch[s]={int(x) for x,cc in zip(u,c) if cc>=40}
    if not R: return list(strokes),[0]
    info={}
    for r in R:
        ys,xs=np.where(reg==r);a=len(xs)
        info[r]=dict(a=a,cen=np.hypot(xs.mean()-W/2,ys.mean()-H/2)/(W/2),simp=a/((np.ptp(xs)+1)*(np.ptp(ys)+1)),mask=reg==r)
    D={r:dilation(info[r]["mask"],disk(8)) for r in R}
    adj={r:{q for q in R if q!=r and (D[r]&info[q]["mask"]).any()} for r in R}
    amax=max(v["a"] for v in info.values())
    sc=lambda r,g:.4*info[r]["a"]/amax+.15*(1-info[r]["cen"])+.3*info[r]["simp"]+.15*g
    order=[max(R,key=lambda r:info[r]["a"])];left=set(R)-set(order)
    while left:
        front=[r for r in left if adj[r]&set(order)] or list(left)
        nx=max(front,key=lambda r:sc(r,len(adj[r]&set(order))/max(1,len(adj[r]))));order.append(nx);left.remove(nx)
    dt={r:ndi.distance_transform_edt(~info[r]["mask"]) for r in R}
    owner={}
    for s in strokes:
        sm=lab==s;best=None
        for r in order:
            if (D[r]&sm).any():best=r;break
        owner[s]=best if best is not None else min(R,key=lambda r:dt[r][sm].min())
    seq=[];bounds=[];last=None
    for r in order:
        mine=[s for s in strokes if owner[s]==r]
        if not mine: continue
        bounds.append(len(seq))
        outline=[s for s in mine if ext[s]>=45 and (len(touch[s])>=2)]
        rest=[s for s in mine if s not in outline]
        for grp in (outline,rest):
            grp=list(grp)
            if not grp: continue
            cur=last if last is not None else max(grp,key=lambda s:ext[s]) 
            if last is None: grp.remove(cur);seq.append(cur);last=cur
            while grp:
                nx=min(grp,key=lambda s:np.linalg.norm(cen[s]-cen[last]));grp.remove(nx);seq.append(nx);last=nx
    return seq,bounds
def cut(seq,bounds,K):
    n=len(seq);cuts=[]
    for k in range(1,K):
        t=round(n*k/K);cand=[b for b in bounds if b>0 and abs(b-t)<=n/K*0.25 and b not in cuts and b>(cuts[-1] if cuts else 0)]
        c=min(cand,key=lambda b:abs(b-t)) if cand else t
        if cuts and c<=cuts[-1]: c=cuts[-1]+1
        cuts.append(c)
    edges=[0]+cuts+[n];return [seq[edges[i]:edges[i+1]] for i in range(K) if edges[i]<edges[i+1]]
if __name__=="__main__":
    rows=[];S=240;print("name        strokes steps sizes")
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        seq,bounds=sequence(mask,lab,strokes)
        K=int(min(8,max(5,round(len(strokes)/9))))
        steps=cut(seq,bounds,K)
        print(f"{nm:11s} {len(strokes):4d}   {len(steps)}  {[len(s) for s in steps]}")
        sheet=Image.new("RGB",(S*8,S),"white");seen=np.zeros(mask.shape,bool)
        for k,g in enumerate(steps):
            new=np.zeros(mask.shape,bool)
            for s in g:new|=lab==s
            new=dilation(new,disk(2));old=dilation(seen,disk(2))
            o=np.full(mask.shape+(3,),255,"uint8");o[old]=(40,32,50);o[new]=(230,57,70)
            sheet.paste(Image.fromarray(o).resize((S,S)),(k*S,0));seen|=new
        rows.append(sheet)
    for pg in range(3):
        page=Image.new("RGB",(S*8,S*5),"white")
        for i in range(5): page.paste(rows[pg*5+i],(0,i*S))
        page.save(f"steps15_{pg+1}.png")
