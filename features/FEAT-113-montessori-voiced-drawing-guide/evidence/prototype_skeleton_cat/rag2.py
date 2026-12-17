import numpy as np, warnings
warnings.filterwarnings("ignore")
from PIL import Image
from skimage.morphology import skeletonize, dilation, disk
from scipy import ndimage as ndi
im=np.asarray(Image.open("line_black.png"))
mask=(im[...,3]>128)&(im[...,:3].sum(2)<300)
mask=ndi.binary_closing(mask,iterations=2)
H,W=mask.shape
sk=skeletonize(mask)
nb=ndi.convolve(sk.astype(int),np.ones((3,3)),mode="constant")-1
br=sk&~dilation(sk&(nb>=3),disk(2))
lab,n=ndi.label(br,structure=np.ones((3,3)))
sz=ndi.sum(br,lab,range(1,n+1)); strokes=[i+1 for i,s in enumerate(sz) if s>=12]
# regions = enclosed white areas
reg,m=ndi.label(~mask)
border=set(np.unique(np.r_[reg[0],reg[-1],reg[:,0],reg[:,-1]]))
areas=ndi.sum(np.ones_like(reg),reg,range(1,m+1))
R=[i for i in range(1,m+1) if i not in border and areas[i-1]>=250]
print("regions",len(R),[int(areas[i-1]) for i in R])
cy,cx=H/2,W/2
info={}
for r in R:
    ys,xs=np.where(reg==r); a=len(xs)
    cen=np.hypot(xs.mean()-cx,ys.mean()-cy)/(W/2)
    # simplicity: area / convex-ish bbox fill
    box=(np.ptp(xs)+1)*(np.ptp(ys)+1); simp=a/box
    info[r]=dict(a=a,cen=cen,simp=simp,mask=reg==r)
# adjacency (regions touching through a line of <=10px)
D={r:dilation(info[r]["mask"],disk(7)) for r in R}
adj={r:{q for q in R if q!=r and (D[r]&info[q]["mask"]).any()} for r in R}
amax=max(v["a"] for v in info.values())
def score(r,g): v=info[r]; return .4*v["a"]/amax+.15*(1-v["cen"])+.3*v["simp"]+.15*g
order=[];left=set(R)
first=max(R,key=lambda r:info[r]["a"]);order.append(first);left.remove(first)
while left:
    front=[r for r in left if adj[r]&set(order)] or list(left)
    nxt=max(front,key=lambda r:score(r,len(adj[r]&set(order))/max(1,len(adj[r]))))
    order.append(nxt);left.remove(nxt)
print("order areas",[info[r]["a"] for r in order])
# stroke -> first region (in order) it touches; else nearest region by distance
pos={r:k for k,r in enumerate(order)}
owner={}
dt={r:ndi.distance_transform_edt(~info[r]["mask"]) for r in R}
for s in strokes:
    sm=lab==s; best=None
    for r in order:
        if (D[r]&sm).any(): best=r;break
    if best is None: best=min(R,key=lambda r:dt[r][sm].min())
    owner[s]=best

ext={};cen_s={}
for st in strokes:
    ys,xs=np.where(lab==st);ext[st]=max(np.ptp(xs),np.ptp(ys));cen_s[st]=(xs.mean(),ys.mean())
steps=[]
for r in order:
    mine=[st for st in strokes if owner[st]==r]
    if not mine: continue
    rc=np.array([np.where(info[r]["mask"])[1].mean(),np.where(info[r]["mask"])[0].mean()])
    rad=np.sqrt(info[r]["a"])
    outline=[st for st in mine if ext[st]>=45]
    small=[st for st in mine if ext[st]<45]
    inner=[st for st in small if np.hypot(*(np.array(cen_s[st])-rc))<0.38*rad]
    rim=[st for st in small if st not in inner]
    for grp in (outline,inner,rim):
        if grp: steps.append(grp)
print("steps",len(steps),[len(g) for g in steps])
K=min(9,len(steps))
S=300;sheet=Image.new("RGB",(S*5,S*2),"white");seen=np.zeros((H,W),bool)
for k,g in enumerate(steps[:10]):
    new=np.zeros((H,W),bool)
    for st in g:new|=lab==st
    new=dilation(new,disk(2)); old=dilation(seen,disk(2))
    out=np.full((H,W,3),255,"uint8");out[old]=(40,32,50);out[new]=(230,57,70)
    sheet.paste(Image.fromarray(out).resize((S,S)),((k%5)*S,(k//5)*S));seen|=new
sheet.save("rag_sheet2.png")
