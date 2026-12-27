import numpy as np, warnings, sys
warnings.filterwarnings("ignore")
from PIL import Image
from skimage.morphology import skeletonize, dilation, disk, remove_small_objects
from scipy import ndimage as ndi
import pathlib
P=str(pathlib.Path(__file__).resolve().parents[4] / "backend/src/sketch2life/resources/guide_photos") + "/"
NAMES="cat dog chicken fish elephant car bicycle boat train airplane doctor teacher chef firefighter police".split()
def run(name):
    g=np.asarray(Image.open(P+name+".jpg").convert("L")).astype(int)
    mask=g<85
    mask=remove_small_objects(mask,60)
    mask=ndi.binary_closing(mask,iterations=2)
    H,W=mask.shape
    sk=skeletonize(mask)
    nb=ndi.convolve(sk.astype(int),np.ones((3,3)),mode="constant")-1
    br=sk&~dilation(sk&(nb>=3),disk(2))
    lab,n=ndi.label(br,structure=np.ones((3,3)))
    sz=ndi.sum(br,lab,range(1,n+1)); strokes=[i+1 for i,s in enumerate(sz) if s>=12]
    reg,m=ndi.label(~mask)
    border=set(np.unique(np.r_[reg[0],reg[-1],reg[:,0],reg[:,-1]]))
    areas=ndi.sum(np.ones_like(reg),reg,range(1,m+1))
    R=[i for i in range(1,m+1) if i not in border and areas[i-1]>=250]
    info={}
    for r in R:
        ys,xs=np.where(reg==r);a=len(xs)
        cen=np.hypot(xs.mean()-W/2,ys.mean()-H/2)/(W/2);simp=a/((np.ptp(xs)+1)*(np.ptp(ys)+1))
        info[r]=dict(a=a,cen=cen,simp=simp,mask=reg==r)
    if not R: return mask,lab,strokes,[],{},0
    D={r:dilation(info[r]["mask"],disk(7)) for r in R}
    adj={r:{q for q in R if q!=r and (D[r]&info[q]["mask"]).any()} for r in R}
    amax=max(v["a"] for v in info.values())
    sc=lambda r,g:.4*info[r]["a"]/amax+.15*(1-info[r]["cen"])+.3*info[r]["simp"]+.15*g
    order=[max(R,key=lambda r:info[r]["a"])];left=set(R)-set(order)
    while left:
        front=[r for r in left if adj[r]&set(order)] or list(left)
        nx=max(front,key=lambda r:sc(r,len(adj[r]&set(order))/max(1,len(adj[r]))));order.append(nx);left.remove(nx)
    owner={}
    dt={r:ndi.distance_transform_edt(~info[r]["mask"]) for r in R}
    for s in strokes:
        sm=lab==s;best=None
        for r in order:
            if (D[r]&sm).any():best=r;break
        owner[s]=best if best is not None else min(R,key=lambda r:dt[r][sm].min())
    steps=[[s for s in strokes if owner[s]==r] for r in order]
    steps=[s for s in steps if s]
    return mask,lab,strokes,steps,info,len(R)
rows=[]
for nm in NAMES:
    mask,lab,strokes,steps,info,nr=run(nm)
    print(f"{nm:11s} strokes={len(strokes):3d} regions={nr:2d} steps={len(steps)} sizes={[len(s) for s in steps]}")
    S=240;K=6
    sheet=Image.new("RGB",(S*(K+1),S),"white")
    rng=np.random.default_rng(1);col=np.full(mask.shape+(3,),255,"uint8")
    for s in strokes: col[dilation(lab==s,disk(2))]=rng.integers(0,200,3)
    sheet.paste(Image.fromarray(col).resize((S,S)),(0,0))
    # merge into K steps
    groups=np.array_split(np.arange(len(steps)),min(K,max(1,len(steps)))) if steps else []
    seen=np.zeros(mask.shape,bool)
    for k,gi in enumerate(groups):
        new=np.zeros(mask.shape,bool)
        for j in gi:
            for s in steps[j]: new|=lab==s
        new=dilation(new,disk(2));old=dilation(seen,disk(2))
        o=np.full(mask.shape+(3,),255,"uint8");o[old]=(40,32,50);o[new]=(230,57,70)
        sheet.paste(Image.fromarray(o).resize((S,S)),((k+1)*S,0));seen|=new
    rows.append(sheet)
full=Image.new("RGB",(rows[0].width,rows[0].height*5),"white")
for pg in range(3):
    page=Image.new("RGB",(rows[0].width,rows[0].height*5),"white")
    for i in range(5): page.paste(rows[pg*5+i],(0,i*rows[0].height))
    page.save(f"all15_{pg+1}.png")
