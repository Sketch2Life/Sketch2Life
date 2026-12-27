import numpy as np, warnings
warnings.filterwarnings("ignore")
from PIL import Image
from skimage.morphology import dilation, disk
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import cdist,squareform
from steps15 import *
def clusters(mask,lab,strokes,K):
    pts={};cen={};ln={}
    for s in strokes:
        ys,xs=np.where(lab==s);p=np.c_[xs,ys][::4];pts[s]=p;cen[s]=p.mean(0);ln[s]=len(xs)
    n=len(strokes);Dm=np.zeros((n,n))
    for i in range(n):
        for j in range(i+1,n):
            Dm[i,j]=Dm[j,i]=cdist(pts[strokes[i]],pts[strokes[j]]).min()
    Z=linkage(squareform(Dm),"average")
    cl=fcluster(Z,K,"maxclust")
    groups=[[strokes[i] for i in range(n) if cl[i]==c] for c in np.unique(cl)]
    return groups,cen,ln
def order_groups(groups,cen,ln,H,W):
    tot=[sum(ln[s] for s in g) for g in groups]
    gc=[np.mean([cen[s] for s in g],0) for g in groups]
    # priority: size (bigger first), central, then chain by proximity to already drawn
    sc=lambda i,drawn:.5*tot[i]/max(tot)+.2*(1-np.hypot(*(gc[i]-[W/2,H/2]))/(W/2))+(.3*(1-min(np.hypot(*(gc[i]-gc[j])) for j in drawn)/W) if drawn else 0)
    order=[int(np.argmax(tot))];left=set(range(len(groups)))-set(order)
    while left:
        nx=max(left,key=lambda i:sc(i,order));order.append(nx);left.remove(nx)
    return [groups[i] for i in order]
if __name__=="__main__":
    rows=[];S=240
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        K=int(min(8,max(5,round(len(strokes)/9))))
        g,cen,ln=clusters(mask,lab,strokes,K);steps=order_groups(g,cen,ln,*mask.shape)
        print(nm,len(strokes),[len(s) for s in steps])
        sheet=Image.new("RGB",(S*8,S),"white");seen=np.zeros(mask.shape,bool)
        for k,gg in enumerate(steps):
            new=np.zeros(mask.shape,bool)
            for s in gg:new|=lab==s
            new=dilation(new,disk(2));old=dilation(seen,disk(2))
            o=np.full(mask.shape+(3,),255,"uint8");o[old]=(40,32,50);o[new]=(230,57,70)
            sheet.paste(Image.fromarray(o).resize((S,S)),(k*S,0));seen|=new
        rows.append(sheet)
    for pg in range(3):
        page=Image.new("RGB",(S*8,S*5),"white")
        for i in range(5): page.paste(rows[pg*5+i],(0,i*S))
        page.save(f"clus15_{pg+1}.png")
