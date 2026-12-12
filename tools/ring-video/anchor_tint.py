# Recolor ONLY the gold top of a base frame to the approved frame's look (hue, chroma, lighter hallmark lines). Geometry untouched.
import sys; sys.argv_saved=list(sys.argv); sys.argv=['x','none']
exec(open('/tmp/claude-0/s/243845055370/scratchpad/ring/scripts/qa_k3.py').read().split("gA=[];gB=[]")[0].replace("B=sys.argv_saved[1]; OUT=sys.argv_saved[2]",""))
A='/tmp/claude-0/s/243845055370/scratchpad/gold2/ai/k3/anchors'
fr=cv2.resize(cv2.imread('/tmp/claude-0/s/243845055370/scratchpad/ring-frame-shiny-gold.png'),(W,H),interpolation=cv2.INTER_AREA)
T=plate_stats(fr,masks(fr)[5]); print('target (approved frame)',{k:round(v,1) for k,v in T.items()})
def line_hue(im,m):
    Lab=cv2.cvtColor(im.astype(np.float32)/255.0,cv2.COLOR_BGR2LAB); L,a_,b_=cv2.split(Lab)
    inner=cv2.erode(m.astype(np.uint8),disc(11)).astype(bool); bg=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(21)); dk=np.clip(bg-L,0,None)
    ln=inner&(dk>np.percentile(dk[inner],85)); return float(np.arctan2(b_[ln].mean(),a_[ln].mean())), float(np.median(np.hypot(a_,b_)[ln]))
TLH,TLC=line_hue(fr,masks(fr)[5]); print('approved line hue %.1f deg, chroma %.1f'%(np.degrees(TLH),TLC))
def tint(im,alpha_lines,dh=None,k=None):
    m=masks(im)[5]; s=plate_stats(im,m)
    Lab=cv2.cvtColor(im.astype(np.float32)/255.0,cv2.COLOR_BGR2LAB); L,a,b=cv2.split(Lab); C=np.hypot(a,b); h=np.arctan2(b,a)
    w=cv2.GaussianBlur(cv2.dilate(m.astype(np.uint8),disc(3)).astype(np.float32),(0,0),1.5); w=np.clip(w,0,1)
    inner=cv2.GaussianBlur(cv2.erode(m.astype(np.uint8),disc(9)).astype(np.float32),(0,0),2.0)
    dh=np.radians(T['h']-s['h']) if dh is None else dh; k=T['C']/s['C'] if k is None else k
    h2=h+dh*w; C2=C*(1+(k-1)*w)
    bg=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(31)); dk=np.clip(bg-L,0,None)
    L2=L+alpha_lines*dk*inner+0.8*(T['L']-s['L'])*w          # bring the surface brightness close to the approved frame
    wl=np.clip((dk-3)/9,0,1); wl=(wl*wl*(3-2*wl))*inner          # engraved-line weight
    h2=h2*(1-wl)+TLH*wl; C2=C2*(1-wl)+TLC*wl                       # lines take the approved frame's warm gold-brown
    out=cv2.cvtColor(cv2.merge([np.clip(L2,0,100).astype(np.float32),(C2*np.cos(h2)).astype(np.float32),(C2*np.sin(h2)).astype(np.float32)]),cv2.COLOR_LAB2BGR)
    return np.clip(out*255+0.5,0,255).astype(np.uint8), m
for i,al in ((184,0.45),(296,0.55)):
    base=cv2.imread(f'{A}/base_{i}.png'); out,m=tint(base,al)
    s=plate_stats(out,masks(out)[5]); print(i,'after',{k:round(v,1) for k,v in s.items()} if s else 'mask lost')
    d=np.abs(out.astype(np.int16)-base.astype(np.int16)).max(axis=2); far=~cv2.dilate(m.astype(np.uint8),disc(15)).astype(bool)
    print(i,'pixels changed away from the gold top:',int((d[far]>0).sum()))
    cv2.imwrite(f'{A}/tint_{i}.png',out)
    ov=base.copy(); cnt,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cv2.drawContours(ov,cnt,-1,(255,0,255),2); cv2.imwrite(f'{A}/mask_{i}.jpg',ov)
def crop(im,ref):
    mm=masks(ref)[5]; ys,xs=np.where(mm); cy,cx=int(ys.mean()),int(xs.mean()); r=int(max(np.ptp(ys),np.ptp(xs))*0.62)
    return cv2.resize(im[max(0,cy-r):cy+r,max(0,cx-r):cx+r],(420,420),interpolation=cv2.INTER_CUBIC)
row=[crop(fr,fr)]
for i in (184,296):
    base=cv2.imread(f'{A}/base_{i}.png'); out=cv2.imread(f'{A}/tint_{i}.png'); row+=[crop(base,base),crop(out,base)]
cv2.imwrite(f'{A}/tint_plates.jpg',np.hstack([np.pad(x,((0,0),(0,8),(0,0)),constant_values=255) for x in row]),[cv2.IMWRITE_JPEG_QUALITY,90])
ms=[cv2.resize(cv2.imread(f'{A}/mask_{i}.jpg'),(360,640)) for i in (184,296)]; cv2.imwrite(f'{A}/masks.jpg',np.hstack(ms),[cv2.IMWRITE_JPEG_QUALITY,85]); print('ok')
