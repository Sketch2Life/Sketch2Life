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

ext={};cen_s={};straight={};touch={}
for st in strokes:
    sm=lab==st; ys,xs=np.where(sm)
    ext[st]=max(np.ptp(xs),np.ptp(ys)); cen_s[st]=(xs.mean(),ys.mean())
    # straightness: extent / pixel count
    straight[st]=ext[st]/max(1,len(xs))
    ring=dilation(sm,disk(17))&~mask
    ls=reg[ring]; u,c=np.unique(ls,return_counts=True)
    touch[st]={int(x) for x,cc in zip(u,c) if cc>=40 and x!=0}
bg={i for i in range(1,m+1) if i in border or areas[i-1]<250}
def kind(st):
    t=touch[st]; real={x for x in t if x not in bg}; outside=any(x in bg for x in t)
    if outside and ext[st]<110 and straight[st]>0.8: return "rim"   # short straight, sticks out (whiskers/toes)
    if not outside and len(real)<=1: return "inner"                  # island inside one region (eyes, nose, mouth)
    return "outline"
steps=[]
for r in order:
    mine=[st for st in strokes if owner[st]==r]
    g={"outline":[],"inner":[],"rim":[]}
    for st in mine: g[kind(st)].append(st)
    for key in ("outline","inner","rim"):
        if g[key]: steps.append((r,key,g[key]))
print("steps",len(steps),[(k,len(g)) for _,k,g in steps])
S=300;sheet=Image.new("RGB",(S*5,S*2),"white");seen=np.zeros((H,W),bool)
for k,(r,key,g) in enumerate(steps[:10]):
    new=np.zeros((H,W),bool)
    for st in g:new|=lab==st
    new=dilation(new,disk(2)); old=dilation(seen,disk(2))
    out=np.full((H,W,3),255,"uint8");out[old]=(40,32,50);out[new]=(230,57,70)
    sheet.paste(Image.fromarray(out).resize((S,S)),((k%5)*S,(k//5)*S));seen|=new
sheet.save("rag_sheet3.png")
print("border",border,"bg",bg)
for st in strokes[:12]: print(st,ext[st],round(straight[st],2),touch[st],kind(st))
