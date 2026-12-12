# Pass 1 (Higgsfield's own render) as the base: keep its shading/shine, pull the gold top's hue+chroma to the start-frame look,
# and lighten ONLY the engraved cross lines (black-hat inside the hallmark zone) to the start frame's line depth.
import sys; MYARGS=list(sys.argv); sys.argv=['x','none']
exec(open('/tmp/claude-0/s/243845055370/scratchpad/ring/scripts/qa_k3.py').read().split("gA=[];gB=[]")[0].replace("B=sys.argv_saved[1]; OUT=sys.argv_saved[2]",""))
G='/tmp/claude-0/s/243845055370/scratchpad/gold2/ai'; P1=f'{G}/k3/kling4_v3.mp4'
def masks_p(im,relax=True):
    Lab=cv2.cvtColor(im.astype(np.float32)/255.0,cv2.COLOR_BGR2LAB); L,a,b=cv2.split(Lab); C=np.hypot(a,b); h=np.degrees(np.arctan2(b,a))
    g=((h>68)&(h<118)&(C>8)&(L>22)).astype(np.uint8)
    n,lb,st,_=cv2.connectedComponentsWithStats(g,8)
    seed=((h>74)&(h<110)&(C>15)&(L>45)) if relax else ((h>78)&(h<110)&(C>20)&(L>40))
    cnt=np.bincount(lb[seed],minlength=n)
    sel=[k for k in range(1,n) if st[k,cv2.CC_STAT_AREA]>=400 and cnt[k]>=800 and cnt[k]>=0.15*st[k,cv2.CC_STAT_AREA]]
    if not sel: return None
    m=cv2.morphologyEx(np.isin(lb,sel).astype(np.uint8),cv2.MORPH_CLOSE,disc(15)).astype(bool); return fill_holes(m)
def line_depth(L,m):
    inner=cv2.erode(m.astype(np.uint8),disc(9)).astype(bool)
    if inner.sum()<300: return None,None,None
    dk=np.clip(cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(13))-L,0,None)
    ln=(inner&(dk>6)).astype(np.uint8)
    n,lb,st,_=cv2.connectedComponentsWithStats(ln,8)
    keep=[k for k in range(1,n) if st[k,cv2.CC_STAT_AREA]>=25]
    if not keep: return dk,None,None
    lines=np.isin(lb,keep)
    zone=cv2.dilate(lines.astype(np.uint8),disc(7)).astype(bool)&inner
    return dk,zone,float(np.percentile(dk[lines],75)) if lines.sum()>=150 else None
def tint(bgr,m,sC,sh,TC,TH,dark,TD,TLH=np.radians(72.0),TLC=24.0):
    Lab=cv2.cvtColor(bgr.astype(np.float32),cv2.COLOR_BGR2LAB); L,a,b=cv2.split(Lab); C=np.hypot(a,b); h=np.arctan2(b,a)
    mu=m.astype(np.uint8)
    w=np.clip(cv2.GaussianBlur(cv2.dilate(mu,disc(3)).astype(np.float32),(0,0),1.5),0,1)
    hd=np.degrees(h); band=cv2.dilate(mu,disc(25)).astype(bool)&~m
    cand=band&(hd>=58)&(hd<=100)&(C>=18)&(L<=55)
    nl,lbl=cv2.connectedComponents((m|cand).astype(np.uint8),connectivity=8)
    keep=np.unique(lbl[m]); keep=keep[keep>0]; ext=np.isin(lbl,keep)&~m
    wr=np.clip(cv2.GaussianBlur(ext.astype(np.float32),(0,0),1.0),0,1)*(1-w)
    k=TC/max(sC,1e-3); dh=TH-sh
    h2=h+dh*w; C2=C*(1+(k-1)*w); L2=L.copy()
    dk,zone,_=line_depth(L,m); zw=np.zeros_like(L)
    if zone is not None and dark is not None:
        zw=np.clip(cv2.GaussianBlur(zone.astype(np.float32),(0,0),1.5),0,1)
        g=float(np.clip(TD/max(dark,1e-3),0,1))
        L2=L+(1-g)*dk*zw
        wl=np.clip((dk-3)/9,0,1); wl=(wl*wl*(3-2*wl))*zw
        h2=h2*(1-wl)+TLH*wl; C2=C2*(1-wl)+TLC*wl
    hr=np.radians(72.0)+(h-np.radians(62.0))*0.3; Cr=C*0.7
    h2=h2*(1-wr)+hr*wr; C2=C2*(1-wr)+Cr*wr
    o=np.clip(cv2.cvtColor(cv2.merge([np.clip(L2,0,100).astype(np.float32),(C2*np.cos(h2)).astype(np.float32),(C2*np.sin(h2)).astype(np.float32)]),cv2.COLOR_LAB2BGR),0,1)
    return bgr+(o-bgr)*np.maximum(np.maximum(w,wr),zw)[...,None], ext
if MYARGS[1]=='test':
    want=[0,12,30,45,184,224,296,312]; A={};P={}
    for i,(a,p) in enumerate(zip(frames(SRC),frames(P1))):
        if i in want: A[i]=a.copy(); P[i]=p.copy()
        if i>max(want): break
    TD=float(MYARGS[2]); variants=[(float(x.split(':')[0]),float(x.split(':')[1])) for x in MYARGS[3:]]
    rows=[]
    for i in want:
        mb=masks(A[i])[5]; mp=masks_p(P[i]); ms=masks_p(P[i],relax=False)
        iou=lambda x,y: (x&y).sum()/max((x|y).sum(),1) if x is not None and y is not None else None
        print(i,'mask base',0 if mb is None else int(mb.sum()),'pass1 relaxed',0 if mp is None else int(mp.sum()),'strict',0 if ms is None else int(ms.sum()),'IoU(base,p1)',None if iou(mb,mp) is None else round(iou(mb,mp),3))
        m=mp if mp is not None else mb
        if m is None: continue
        s=plate_stats(P[i],m); Lab=cv2.cvtColor(P[i].astype(np.float32)/255,cv2.COLOR_BGR2LAB)
        dk,zone,dark=line_depth(Lab[...,0],m)
        print('   pass1 stats',{kk:round(v,1) for kk,v in s.items()},'line depth p75',None if dark is None else round(dark,1))
        ys,xs=np.where(m); y0,y1,x0,x1=max(0,ys.min()-40),min(H,ys.max()+40),max(0,xs.min()-40),min(W,xs.max()+40)
        tiles=[P[i][y0:y1,x0:x1]]
        for TC,THd in variants:
            o,_=tint(P[i].astype(np.float32)/255,m,s['C'],np.radians(s['h']),TC,np.radians(THd),dark,TD)
            o8=np.clip(o*255,0,255).astype(np.uint8); s2=plate_stats(o8,m); print('   ->',TC,THd,{kk:round(v,1) for kk,v in s2.items()})
            tiles.append(o8[y0:y1,x0:x1])
        t=[cv2.resize(x,(300,int(300*(y1-y0)/(x1-x0)))) for x in tiles]
        r=np.hstack(sum([[x,np.full((x.shape[0],6,3),255,np.uint8)] for x in t],[]))
        cv2.putText(r,f'{i}',(6,24),cv2.FONT_HERSHEY_SIMPLEX,0.8,(0,0,255),2); rows.append(r)
    Wd=max(r.shape[1] for r in rows)
    cv2.imwrite(f'{G}/k6/test.jpg',np.vstack([np.pad(r,((0,6),(0,Wd-r.shape[1]),(0,0)),constant_values=255) for r in rows]),[cv2.IMWRITE_JPEG_QUALITY,86]); print('ok')
