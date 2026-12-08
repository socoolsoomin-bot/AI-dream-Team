import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from scipy import ndimage as ndi
import sys, os
D=os.path.dirname(os.path.abspath(__file__))
im=Image.open(f'{D}/ch.jpg').convert('RGB')
im=ImageEnhance.Color(im).enhance(1.15)
A=np.asarray(im).astype(np.float32)
H,W,_=A.shape
# paper estimate: local bright background (blurred max)
paper=np.asarray(im.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(40))).astype(np.float32)
d=(paper-A).max(axis=2)
ink=d>28
s=1659/1500
def box(b): return tuple(min(int(v*s),W if i%2==0 else H) for i,v in enumerate(b))
specs={'monster':((130,890,1170,2000),12,0.02),
 'lamprey':((610,550,1040,720),6,0.05),
 'clown':((280,170,490,400),6,0.03),
 'jelly':((0,0,1200,420),8,0.3),
 'hammer':((1140,370,1470,970),8,0.05)}
used=np.zeros((H,W),bool)
def sticker(mask_full, name, border=14, fill=True):
    ys,xs=np.where(mask_full); y0,y1,x0,x1=ys.min(),ys.max()+1,xs.min(),xs.max()+1
    pad=border+6
    y0=max(0,y0-pad);x0=max(0,x0-pad);y1=min(H,y1+pad);x1=min(W,x1+pad)
    m=mask_full[y0:y1,x0:x1]
    out_m=ndi.binary_dilation(m,iterations=border)
    if fill: out_m=ndi.binary_fill_holes(out_m)
    alpha=Image.fromarray((out_m*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    # scan-like cleanup: divide by paper colour so paper turns white and crayon keeps its hue
    rgb=np.clip(A[y0:y1,x0:x1]/np.maximum(paper[y0:y1,x0:x1],1)*255,0,255)
    img=Image.fromarray(rgb.astype(np.uint8)).convert('RGBA'); img.putalpha(alpha)
    img.save(f'{D}/assets/{name}.png'); print(name,(x0,y0),img.size)
    return (x0,y0)
pos={}
for name,(b,dil,keep) in specs.items():
    x0,y0,x1,y1=box(b)
    m=np.zeros((H,W),bool); m[y0:y1,x0:x1]=ink[y0:y1,x0:x1]
    if name=='jelly':
        cx0,cy0,cx1,cy1=box((280,170,490,400)); m[cy0:cy1,cx0:cx1]=False
    md=ndi.binary_dilation(m,iterations=dil)
    lab,n=ndi.label(md); sizes=ndi.sum(md,lab,range(1,n+1))
    big=sizes.max(); ok=[i+1 for i,sz in enumerate(sizes) if sz>=keep*big]
    if name=='monster': ok=[int(np.argmax(sizes))+1]
    comp=np.isin(lab,ok)&m
    used|=ndi.binary_dilation(comp,iterations=10)
    pos[name]=sticker(comp,name,border=16 if name=='monster' else 12, fill=name in ('monster','hammer','clown'))
# coral: reddish strokes not used by others
r,g,b=A[...,0],A[...,1],A[...,2]
red=(r-g>45)&(r-b>25)&ink&~used
red=ndi.binary_opening(red,iterations=1)
lab,n=ndi.label(ndi.binary_dilation(red,iterations=4)); sizes=ndi.sum(red,lab,range(1,n+1))
keep=[i+1 for i,sz in enumerate(sizes) if sz>150]
coral=np.isin(lab,keep)&red
coral[:int(560*s)]=False
pos['coral']=sticker(coral,'coral',border=5,fill=False)
import json; json.dump({k:list(map(int,v)) for k,v in pos.items()},open(f'{D}/assets/pos.json','w'))
