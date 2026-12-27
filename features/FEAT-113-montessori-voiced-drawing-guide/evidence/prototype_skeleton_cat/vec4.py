import numpy as np, warnings, json
warnings.filterwarnings("ignore")
from PIL import Image, ImageDraw
from scipy.sparse.csgraph import minimum_spanning_tree, shortest_path
from scipy.sparse import csr_matrix
from scipy.spatial.distance import cdist
from final6 import *
def rdp(p,eps):
    if len(p)<3: return p
    a,b=p[0],p[-1];ab=b-a;L=np.hypot(*ab)
    q=p-a;d=np.abs(ab[0]*q[:,1]-ab[1]*q[:,0])/L if L>0 else np.hypot(q[:,0],q[:,1])
    i=int(np.argmax(d))
    if d[i]>eps: return np.vstack([rdp(p[:i+1],eps)[:-1],rdp(p[i:],eps)])
    return np.vstack([a,b])
def chaikin(p,n=2):
    for _ in range(n):
        q=[p[0]]
        for a,b in zip(p[:-1],p[1:]): q+=[.75*a+.25*b,.25*a+.75*b]
        q.append(p[-1]);p=np.array(q)
    return p
def trace(pix,link=10):
    if len(pix)<3: return pix.astype(float)
    D=cdist(pix,pix);D[D>link]=0
    T=minimum_spanning_tree(csr_matrix(D))
    G=T+T.T
    d0=shortest_path(G,unweighted=True,indices=0);a=int(np.argmax(np.where(np.isinf(d0),-1,d0)))
    d1,pred=shortest_path(G,unweighted=True,indices=a,return_predecessors=True)
    b=int(np.argmax(np.where(np.isinf(d1),-1,d1)));path=[b]
    while path[-1]!=a: path.append(pred[path[-1]])
    return pix[path[::-1]].astype(float)
def vector_stroke(lab,s):
    comp,nc=ndi.label(lab==s,structure=np.ones((3,3)));res=[]
    for c in range(1,nc+1):
        ys,xs=np.where(comp==c)
        if len(xs)<4: continue
        p=trace(np.c_[xs,ys]);p=rdp(p,2.0)
        if len(p)>25: p=rdp(p,4.0)
        res.append(chaikin(p,2))
    return res
if __name__=="__main__":
    rows=[];S=200;out={}
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        steps,pts=make_steps(nm,mask,lab,strokes)
        vec={s:vector_stroke(lab,s) for g in steps for s in g}
        out[nm]=[[ [[round(float(x),1),round(float(y),1)] for x,y in q] for s in g for q in vec[s]] for g in steps]
        sheet=Image.new("RGB",(S*10,S),"white")
        for k in range(len(steps)):
            im=Image.new("RGB",(768,768),"white");dr=ImageDraw.Draw(im)
            for j,g in enumerate(steps[:k+1]):
                col=(230,57,70) if j==k else (40,32,50)
                for s in g:
                  for arr in vec[s]:
                    p=[tuple(q) for q in arr]
                    dr.line(p,fill=col,width=6,joint="curve")
                    for q in (p[0],p[-1]): dr.ellipse([q[0]-3,q[1]-3,q[0]+3,q[1]+3],fill=col)
            sheet.paste(im.resize((S,S),Image.LANCZOS),(k*S,0))
        rows.append(sheet);print(nm,"done",flush=True)
    for pg in range(3):
        page=Image.new("RGB",(S*10,S*5),"white")
        for i in range(5): page.paste(rows[pg*5+i],(0,i*S))
        page.save(f"vec4_{pg+1}.png")
    json.dump(out,open("vec4.json","w"))
    print("DONE",flush=True)
