# v8: Higgsfield pass 1 as the base. Per frame: gold pixels of the top pulled (hue+chroma only, shine kept) to one champagne look,
# and ONLY the engraved cross lines lifted to the start frame's line contrast. Untouched pixels stay byte-identical (YUV deltas).
import sys; V8ARGS=list(sys.argv); sys.argv=['x','none']
exec(open('/tmp/claude-0/s/243845055370/scratchpad/ring/scripts/hallmark.py').read().replace("if MYARGS[1]=='test':","if False:"))
OUT=V8ARGS[1]; TC=float(V8ARGS[2]); THd=float(V8ARGS[3]); RT=float(V8ARGS[4])
def yuv_frames(src):
    p=subprocess.Popen(['ffmpeg','-v','error','-i',src,'-f','rawvideo','-pix_fmt','yuv420p','-'],stdout=subprocess.PIPE); n=W*H*3//2
    while True:
        buf=p.stdout.read(n)
        if len(buf)<n: break
        a=np.frombuffer(buf,np.uint8); yield a[:W*H].reshape(H,W), a[W*H:W*H*5//4].reshape(H//2,W//2), a[W*H*5//4:].reshape(H//2,W//2)
def yuv2bgr(Y,U,V):
    y=(Y.astype(np.float32)-16)/219; cb=(cv2.resize(U,(W,H),interpolation=cv2.INTER_LINEAR).astype(np.float32)-128)/224
    cr=(cv2.resize(V,(W,H),interpolation=cv2.INTER_LINEAR).astype(np.float32)-128)/224
    return np.clip(cv2.merge([y+1.8556*cb, y-0.1873*cb-0.4681*cr, y+1.5748*cr]),0,1)
def ycc(bgr):
    b,g,r=cv2.split(bgr); y=0.2126*r+0.7152*g+0.0722*b; return y,(b-y)/1.8556,(r-y)/1.5748
def sstep(x,lo,hi): t=np.clip((x-lo)/(hi-lo),0,1); return t*t*(3-2*t)
def analyse(L,C,hd,region,mp,mb=None):
    dk13=np.clip(cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(13))-L,0,None); dk21=np.clip(cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(21))-L,0,None)
    zone=np.zeros((H,W),bool)
    src_m=(mp if mp is not None else np.zeros((H,W),bool))|(mb if mb is not None else np.zeros((H,W),bool))
    if src_m.sum()>3000:
        mp_=mp if mp is not None else mb
        f=fill_holes(cv2.morphologyEx(src_m.astype(np.uint8),cv2.MORPH_CLOSE,disc(25)).astype(bool))
        cs,_=cv2.findContours(f.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
        hull=np.zeros((H,W),np.uint8); cv2.fillPoly(hull,[cv2.convexHull(np.vstack(cs))],1)
        hin=cv2.erode(hull,disc(9)).astype(bool)
        Cb=cv2.GaussianBlur(C,(0,0),4)
        La_,aa_,bb_=cv2.split(cv2.merge([L,C*np.cos(np.radians(hd)),C*np.sin(np.radians(hd))]).astype(np.float32))
        Lw=(np.clip(L,0,100)/100.0)**2; hb=np.degrees(np.arctan2(cv2.GaussianBlur(bb_*Lw,(0,0),6),cv2.GaussianBlur(aa_*Lw,(0,0),6)))
        bgL=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(21)); hin&=~((hb<62)&(cv2.GaussianBlur(bgL,(0,0),4)>50))
        ln=(hin&(dk13>6)&(Cb>10)).astype(np.uint8)
        n,lb,st,_=cv2.connectedComponentsWithStats(ln,8); keep=[k for k in range(1,n) if st[k,cv2.CC_STAT_AREA]>=25]
        if keep:
            l13=np.isin(lb,keep).astype(np.float32); dens=cv2.GaussianBlur(l13,(0,0),12)
            n2,lb2,st2,_=cv2.connectedComponentsWithStats((dens>0.20).astype(np.uint8),8)
            if n2>1:
                big=1+int(np.argmax(st2[1:,cv2.CC_STAT_AREA])); hall=cv2.dilate((lb2==big).astype(np.uint8),disc(13)).astype(bool)
                deep=hin&hall&((dk13>6)|(dk21>10))&(Cb>8)
                zone=cv2.dilate(deep.astype(np.uint8),disc(9)).astype(bool)&hin&hall
    m=None
    if mp is not None:
        inner=cv2.erode(mp.astype(np.uint8),disc(9)).astype(bool)
        if inner.sum()>2000 and zone.sum()>300:
            surf=inner&~zone&(dk21<np.percentile(dk21[inner],50))
            zz=dk21[zone]; core=zone&(dk21>=np.percentile(zz,70))
            if surf.sum()>800 and core.sum()>100:
                m=dict(sL=float(np.median(L[surf])),sC=float(np.median(C[surf])),sh=float(np.median(hd[surf])),
                       lL=float(np.median(L[core])),dkc=float(np.median(dk21[core])),lC=float(np.median(C[core])),lh=float(np.median(hd[core])))
    return dk13,dk21,zone,m
def valid(m):
    # a real gold top: big, compact, not a thin strip (the band's warm-lit inside with its lettering must never qualify)
    if m is None or m.sum()<8000: return None
    cs,_=cv2.findContours(m.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); c=max(cs,key=cv2.contourArea)
    hull=cv2.convexHull(c); sol=cv2.contourArea(c)/max(cv2.contourArea(hull),1); (cx,cy),(w_,h_),_=cv2.minAreaRect(c)
    if sol<0.55 or max(w_,h_)/max(min(w_,h_),1)>4: return None
    return m
# ---- pass A: masks and measurements on pass 1, base masks as a safety net for the region
MP={};MB={};ST={}
for i,(p,b) in enumerate(zip(frames(P1),frames(SRC))):
    mp=valid(masks_p(p)); mb=valid(masks(b)[5])
    MP[i]=None if mp is None else np.packbits(mp); MB[i]=None if mb is None else np.packbits(mb)
    if mp is None: continue
    Lab=cv2.cvtColor(p.astype(np.float32)/255,cv2.COLOR_BGR2LAB); L=Lab[...,0]; C=np.hypot(Lab[...,1],Lab[...,2]); hd=np.degrees(np.arctan2(Lab[...,2],Lab[...,1]))
    region=cv2.dilate(mp.astype(np.uint8),disc(31)).astype(bool)
    _,_,_,m=analyse(L,C,hd,region,mp,mb)
    if m and all(np.isfinite(v) for v in m.values()): ST[i]=m
N=i+1; unp=lambda x: None if x is None else np.unpackbits(x)[:W*H].reshape(H,W).astype(bool)
okb=[j for j in range(N) if MB.get(j) is not None]
for j in range(N):
    if MP.get(j) is not None and not any(abs(j-q)<=4 for q in okb):
        MP[j]=None; ST.pop(j,None)
print('pass-1 shapes kept',sum(1 for j in range(N) if MP.get(j) is not None),'| base shapes',len(okb))
st0=[ST[j] for j in range(0,8) if j in ST]
TCON=float(np.median([s['sL']-s['lL'] for s in st0])); TLC=float(np.median([s['lC'] for s in st0])); TLH=np.radians(float(np.median([s['lh'] for s in st0])))
print('frames',N,'| measured',len(ST),'| start: line contrast %.1f, line C %.1f, line hue %.1f'%(TCON,TLC,np.degrees(TLH)),'| gold target C',TC,'h',THd)
idx=np.array(sorted(ST))
def par(i):
    near=[j for j in idx if abs(j-i)<=5]
    if not near: near=[int(idx[np.argmin(np.abs(idx-i))])]
    k=float(np.clip(np.median([TC/ST[j]['sC'] for j in near]),0.55,1.08)); dh=float(np.clip(np.median([THd-ST[j]['sh'] for j in near]),-9,2))
    r=np.median([np.clip((RT*ST[j]['sL']-ST[j]['lL'])/max(ST[j]['dkc'],1e-3),0,0.85) for j in near])
    return float(k),float(np.radians(dh)),float(r)
# ---- pass B: render
enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{W}x{H}','-r','24','-i','-','-i',AUD,
    '-map','0:v','-map','1:a','-c:v','libx264','-crf','14','-preset','slow','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709',
    '-colorspace','bt709','-color_range','tv','-c:a','copy','-movflags','+faststart',OUT],stdin=subprocess.PIPE)
LOG=[]; far_changed=0; skin_changed=0; ORG=[]; SK=[]
for i,(Y,U,V) in enumerate(yuv_frames(P1)):
    ms=[unp(MP.get(j)) for j in range(i-3,i+4) if MP.get(j) is not None]; mb=unp(MB.get(i)); pr=par(i)
    if (not ms and mb is None) or pr is None: enc.stdin.write(Y.tobytes()+U.tobytes()+V.tobytes()); LOG.append((i,None)); continue
    u=np.zeros((H,W),bool)
    for m in ms: u|=m
    if mb is not None: u|=mb
    region=cv2.dilate(u.astype(np.uint8),disc(31)).astype(bool); rs=np.clip(cv2.GaussianBlur(region.astype(np.float32),(0,0),6),0,1)
    k,dh,r=pr
    bgr=yuv2bgr(Y,U,V); Lab=cv2.cvtColor(bgr.astype(np.float32),cv2.COLOR_BGR2LAB); L,a,b=cv2.split(Lab); C=np.hypot(a,b); h=np.arctan2(b,a); hd=np.degrees(h)
    mp=unp(MP.get(i)); dk13,dk21,zone,_=analyse(L,C,hd,region,mp,mb)
    wg=sstep(hd,68,74)*(1-sstep(hd,102,110))*sstep(C,10,16)*rs
    h2=h+dh*wg; C2=C*(1+(k-1)*wg)
    if mp is not None:
        mu=mp.astype(np.uint8); cand=cv2.dilate(mu,disc(15)).astype(bool)&~mp&(hd>50)&(hd<72)&(C>36)&(L>40)&(cv2.dilate(mb.astype(np.uint8),disc(5)).astype(bool) if mb is not None else False)
        nl,lbl=cv2.connectedComponents((mp|cand).astype(np.uint8),connectivity=8); kp=np.unique(lbl[mp]); kp=kp[kp>0]; org=np.isin(lbl,kp)&~mp
        wo=np.clip(cv2.GaussianBlur(org.astype(np.float32),(0,0),1.0),0,1)*(1-wg)
        h2=h2*(1-wo)+np.radians(THd-6)*wo; C2=C2*(1-wo)+np.minimum(C2,TC*1.15)*wo; ORG.append(int(org.sum()))
    else: wo=np.zeros_like(L)
    zw=np.clip(cv2.GaussianBlur(zone.astype(np.float32),(0,0),1.5),0,1)*rs
    bg31=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(31)); lift=np.clip(RT*bg31-L,0,None); L2=L+zw*lift
    wl=np.maximum(sstep(dk13,3,12),sstep(lift,2,10))*zw
    A2=C2*np.cos(h2); B2=C2*np.sin(h2); A2=A2*(1-wl)+TLC*np.cos(TLH)*wl; B2=B2*(1-wl)+TLC*np.sin(TLH)*wl
    o=np.clip(cv2.cvtColor(cv2.merge([np.clip(L2,0,100).astype(np.float32),A2.astype(np.float32),B2.astype(np.float32)]),cv2.COLOR_LAB2BGR),0,1)
    wt=np.maximum(np.maximum(wg,zw),wo); o=bgr+(o-bgr)*wt[...,None]
    y0,cb0,cr0=ycc(bgr); y1,cb1,cr1=ycc(o)
    dY=219*(y1-y0); dU=cv2.resize(224*(cb1-cb0),(W//2,H//2),interpolation=cv2.INTER_AREA); dV=cv2.resize(224*(cr1-cr0),(W//2,H//2),interpolation=cv2.INTER_AREA)
    Yn=np.clip(np.round(Y+dY),0,255).astype(np.uint8); Un=np.clip(np.round(U+dU),0,255).astype(np.uint8); Vn=np.clip(np.round(V+dV),0,255).astype(np.uint8)
    far=cv2.dilate(region.astype(np.uint8),disc(15))==0; far_changed+=int((Yn[far]!=Y[far]).sum())
    skin=region&(hd>20)&(hd<62)&(C>12)&~cv2.dilate(u.astype(np.uint8),disc(5)).astype(bool); sc=int((np.abs(Yn.astype(int)-Y.astype(int))[skin]>1).sum()); skin_changed+=sc
    if sc>50: SK.append((i,sc))
    LOG.append((i,(round(k,2),round(np.degrees(dh),1),round(r,2),int(zone.sum()),int((Yn!=Y).sum()))))
    enc.stdin.write(Yn.tobytes()+Un.tobytes()+Vn.tobytes())
enc.stdin.close(); enc.wait()
print('untouched frames:',[i for i,v in LOG if v is None]); print('frames 84-130 with any luma change:',[(i,v[4]) for i,v in LOG if v and 84<=i<=130 and v[4]>0])
print('sample params (k, dh, line lift, zone px):',[(i,v) for i,v in LOG if v and i%24==0])
print('frames with skin change >50 px:',SK); print('orange bevel px recoloured: frames',sum(1 for x in ORG if x),'max',max(ORG) if ORG else 0); print('luma bytes changed far from the gold top (must be 0):',far_changed,'| skin pixels near the ring with luma change >1:',skin_changed)
