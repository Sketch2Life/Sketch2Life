import numpy as np, warnings, sys
warnings.filterwarnings("ignore")
from PIL import Image
from skimage.morphology import skeletonize, dilation, disk, remove_small_objects
from skimage.draw import line as dline
from scipy import ndimage as ndi
import pathlib
P=str(pathlib.Path(__file__).resolve().parents[4] / "backend/src/sketch2life/resources/guide_photos") + "/"
NAMES="cat dog chicken fish elephant car bicycle boat train airplane doctor teacher chef firefighter police".split()
N8=np.ones((3,3))
def line_mask(name):
    g=np.asarray(Image.open(P+name+".jpg").convert("L")).astype(float)
    gb=ndi.gaussian_filter(g,1.2)
    loc=ndi.uniform_filter(gb,45)
    m=(gb<loc-22)&(gb<150)
    m=remove_small_objects(m,120)
    m=ndi.binary_closing(m,structure=disk(3))
    return m
def skel_strokes(mask):
    sk=skeletonize(mask)
    # bridge endpoint gaps <=16px
    nb=ndi.convolve(sk.astype(int),N8,mode="constant")-1
    ends=np.argwhere(sk&(nb==1))
    lab0,_=ndi.label(sk,structure=N8)
    used=set()
    for i,(y,x) in enumerate(ends):
        d=np.hypot(ends[:,0]-y,ends[:,1]-x); d[i]=1e9
        for j in np.argsort(d)[:3]:
            if d[j]>16: break
            if lab0[tuple(ends[j])]==lab0[y,x] and d[j]>6: continue  # same piece far apart: skip (avoid loops)
            if (min(i,j),max(i,j)) in used: break
            used.add((min(i,j),max(i,j)));rr,cc=dline(y,x,*ends[j]);sk[rr,cc]=True;break
    sk=skeletonize(dilation(sk,disk(1)))
    nb=ndi.convolve(sk.astype(int),N8,mode="constant")-1
    junc=sk&(nb>=3)
    jd=dilation(junc,disk(2))
    br=sk&~jd
    lab,n=ndi.label(br,structure=N8)
    # prune tiny spurs
    sz=ndi.sum(br,lab,range(1,n+1))
    for i,s in enumerate(sz):
        if s<10: lab[lab==i+1]=0
    # merge branches through junctions by direction continuity
    jl,jn=ndi.label(dilation(jd,disk(2)),structure=N8)
    parent={}
    def find(a):
        while parent.setdefault(a,a)!=a: parent[a]=parent[parent[a]];a=parent[a]
        return a
    for j in range(1,jn+1):
        jm=jl==j; cy,cx=ndi.center_of_mass(jm)
        ids=[i for i in np.unique(lab[dilation(jm,disk(2))]) if i]
        vec={}
        for i in ids:
            ys,xs=np.where(lab==i);d=np.hypot(ys-cy,xs-cx);k=d<16
            if k.sum()<3: continue
            v=np.array([cx-xs[k].mean(),cy-ys[k].mean()]);v/=np.linalg.norm(v)+1e-9;vec[i]=v
        cand=sorted(((np.dot(vec[a],vec[b]),a,b) for a in vec for b in vec if a<b))
        used=set()
        for dot,a,b in cand:
            if dot>-0.8: break
            if a in used or b in used: continue
            used|={a,b};parent[find(a)]=find(b)
    out=np.zeros_like(lab)
    for i in np.unique(lab):
        if i: out[lab==i]=find(i)
    ids=[i for i in np.unique(out) if i]
    return sk,out,ids
def plan(mask,lab,strokes,K=6):
    H,W=mask.shape
    reg,m=ndi.label(~mask)
    border=set(np.unique(np.r_[reg[0],reg[-1],reg[:,0],reg[:,-1]]))
    areas=ndi.sum(np.ones_like(reg),reg,range(1,m+1))
    R=[i for i in range(1,m+1) if i not in border and areas[i-1]>=700]
    if not R: return [strokes]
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
    per=[[s for s in strokes if owner[s]==r] for r in order];per=[p for p in per if p]
    total=len(strokes);steps=[];cur=[]
    for p in per:   # balanced budget: close a step once it holds >= total/K strokes
        cur+=p
        if len(cur)>=total/K and len(steps)<K-1: steps.append(cur);cur=[]
    if cur: steps.append(cur)
    return steps
if __name__=="__main__":
    rows=[];S=240
    print("name        strokes  medlen  steps sizes")
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        lens=[(lab==s).sum() for s in strokes]
        steps=plan(mask,lab,strokes)
        print(f"{nm:11s} {len(strokes):4d}   {int(np.median(lens)):4d}   {len(steps)}  {[len(s) for s in steps]}")
        sheet=Image.new("RGB",(S*(len(steps)+1),S),"white")
        rng=np.random.default_rng(1);col=np.full(mask.shape+(3,),255,"uint8")
        for s in strokes: col[dilation(lab==s,disk(2))]=rng.integers(0,200,3)
        sheet.paste(Image.fromarray(col).resize((S,S)),(0,0))
        seen=np.zeros(mask.shape,bool)
        for k,g in enumerate(steps):
            new=np.zeros(mask.shape,bool)
            for s in g:new|=lab==s
            new=dilation(new,disk(2));old=dilation(seen,disk(2))
            o=np.full(mask.shape+(3,),255,"uint8");o[old]=(40,32,50);o[new]=(230,57,70)
            sheet.paste(Image.fromarray(o).resize((S,S)),((k+1)*S,0));seen|=new
        rows.append(sheet)
    W=max(r.width for r in rows)
    for pg in range(3):
        page=Image.new("RGB",(W,S*5),"white")
        for i in range(5): page.paste(rows[pg*5+i],(0,i*S))
        page.save(f"clean15_{pg+1}.png")
