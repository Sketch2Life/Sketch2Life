import numpy as np
from PIL import Image
from skimage.morphology import skeletonize, binary_dilation, disk
from scipy import ndimage as ndi
im=np.asarray(Image.open("line_black.png"))
mask=(im[...,3]>128)&(im[...,:3].sum(2)<300)
mask=ndi.binary_closing(mask,iterations=2)
sk=skeletonize(mask)
nb=ndi.convolve(sk.astype(int),np.ones((3,3)),mode="constant")-1
junction=sk&(nb>=3)
jd=binary_dilation(junction,disk(2))
br=sk&~jd
lab,n=ndi.label(br,structure=np.ones((3,3)))
sizes=ndi.sum(br,lab,range(1,n+1))
keep=[i+1 for i,s in enumerate(sizes) if s>=12]
print("skeleton px",sk.sum(),"branches",n,"kept",len(keep))
# plan: rule-based priority = length*0.7 + extent ; steps by quantile
info=[]
for i in keep:
    ys,xs=np.where(lab==i)
    ext=max(np.ptp(xs),np.ptp(ys))
    info.append((i,len(xs),ext,xs.mean(),ys.mean()))
info.sort(key=lambda t:-t[2])
K=8
steps=np.array_split(np.arange(len(info)),K)
S=300;sheet=Image.new("RGB",(S*4,S*2),"white")
dark=np.zeros(mask.shape,bool)
for k,idx in enumerate(steps):
    new=np.zeros(mask.shape,bool)
    for j in idx: new|=lab==info[j][0]
    new=binary_dilation(new,disk(2)); old=binary_dilation(dark,disk(2))
    out=np.full(mask.shape+(3,),255,"uint8");out[old]=(40,32,50);out[new]=(230,57,70)
    sheet.paste(Image.fromarray(out).resize((S,S)),((k%4)*S,(k//4)*S)); dark|=new
sheet.save("skel_sheet.png")
# also show all strokes coloured randomly
rng=np.random.default_rng(1);out=np.full(mask.shape+(3,),255,"uint8")
for i in keep: out[binary_dilation(lab==i,disk(2))]=rng.integers(0,200,3)
Image.fromarray(out).save("skel_strokes.png")
