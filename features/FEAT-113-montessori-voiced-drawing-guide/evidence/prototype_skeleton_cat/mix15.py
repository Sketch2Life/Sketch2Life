import numpy as np, warnings, pickle
warnings.filterwarnings("ignore")
from clus15 import *
def make_steps(mask,lab,strokes):
    n=len(strokes);K=int(min(10,max(8,round(n/7))))
    seq,bounds=sequence(mask,lab,strokes)
    g,cen,ln=clusters(mask,lab,strokes,min(n,2*K))
    cid={s:i for i,gg in enumerate(g) for s in gg}
    cands=[i for i in range(1,len(seq)) if cid[seq[i]]!=cid[seq[i-1]]]
    cuts=[]
    for k in range(1,K):
        t=len(seq)*k/K
        pool=[c for c in cands if c>(cuts[-1] if cuts else 0) and abs(c-t)<=len(seq)/K*0.4]
        c=min(pool,key=lambda c:abs(c-t)) if pool else int(round(t))
        if cuts and c<=cuts[-1]: c=cuts[-1]+1
        cuts.append(c)
    e=[0]+cuts+[len(seq)]
    return [seq[e[i]:e[i+1]] for i in range(len(e)-1) if e[i]<e[i+1]]
if __name__=="__main__":
    rows=[];S=200
    for nm in NAMES:
        mask=line_mask(nm);sk,lab,strokes=skel_strokes(mask)
        steps=make_steps(mask,lab,strokes)
        print(nm,len(strokes),len(steps),[len(s) for s in steps],flush=True)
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
        page.save(f"mix15_{pg+1}.png")
    print("DONE",flush=True)
