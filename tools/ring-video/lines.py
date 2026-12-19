# On the Higgsfield pale-gold render: lighten ONLY the engraved flower lines inside the gold plate (+ optional small gold chroma lift).
import sys, json, subprocess, numpy as np, cv2
S='/tmp/claude-0/s/243845055370/scratchpad/gold2'; O=f'{S}/ai/k2'; SRC=f'{O}/kling4_v2.mp4'; AUD=f'{S}/ai/ring-22k-gold-top-higgsfield.mp4'
W,H=720,1280; DV=15
def smooth(x,lo,hi): t=np.clip((x-lo)/(hi-lo),0,1); return t*t*(3-2*t)
def frames(src=SRC):
    p=subprocess.Popen(['ffmpeg','-v','error','-i',src,'-vf','scale=in_color_matrix=bt709:in_range=tv','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    while True:
        b=p.stdout.read(W*H*3)
        if len(b)<W*H*3: break
        yield np.frombuffer(b,np.uint8).reshape(H,W,3)
def disc(d): d=max(3,int(d)|1); return cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(d,d))
def fill_holes(m):
    pad=np.pad((~m).astype(np.uint8),1,constant_values=1); mk=np.zeros((pad.shape[0]+2,pad.shape[1]+2),np.uint8)
    cv2.floodFill(pad,mk,(0,0),2); return m|(pad[1:-1,1:-1]==1)
def masks(im):
    Lab=cv2.cvtColor(im.astype(np.float32)/255.0,cv2.COLOR_BGR2LAB); L,a,b=cv2.split(Lab); C=np.hypot(a,b); h=np.degrees(np.arctan2(b,a))
    g=((h>70)&(h<118)&(C>8)&(L>22)).astype(np.uint8)        # wide enough for gold in shade too; g=cv2.morphologyEx(g,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    n,lb,st,_=cv2.connectedComponentsWithStats(g,8)
    seed=((h>78)&(h<110)&(C>20)&(L>40))                          # real gold: the band's warm silver and skin never reach this
    cnt=np.bincount(lb[seed],minlength=n)
    sel=[i for i in range(1,n) if st[i,cv2.CC_STAT_AREA]>=400 and cnt[i]>=800 and cnt[i]>=0.15*st[i,cv2.CC_STAT_AREA]]
    if not sel: return L,a,b,C,h,None
    m=cv2.morphologyEx(np.isin(lb,sel).astype(np.uint8),cv2.MORPH_CLOSE,disc(15)).astype(bool); m=fill_holes(m)
    return L,a,b,C,h,m
mode=sys.argv[1]
if mode=='measure':
    want=set(range(0,313,6)); rows=[]
    for i,im in enumerate(frames()):
        if i not in want: continue
        L,a,b,C,h,m=masks(im)
        if m is None or m.sum()<6000: continue
        inner=cv2.erode(m.astype(np.uint8),disc(DV)).astype(bool); bg=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(DV)); dk=bg-L
        surf=inner&(dk<2); line=inner&(dk>10)
        if line.sum()<150 or surf.sum()<1500: continue
        rows.append([i,np.median(L[surf]),np.median(C[surf]),np.median(h[surf]),np.median(L[line]),np.median(C[line]),np.median(h[line]),np.median(dk[line])])
    r=np.array(rows); print('frames',len(r))
    for j,n in enumerate(['surface L','surface C','surface hue','line L','line C','line hue','line darkness'],1): print(f'{n:14s} p10/p50/p90',np.percentile(r[:,j],[10,50,90]).round(1))
elif mode=='apply':
    ALPHA,ROT,KC=float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]); out=f'{O}/{sys.argv[5]}'
    cs,sn=float(np.cos(np.radians(ROT))),float(np.sin(np.radians(ROT)))
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','24','-i','-','-i',AUD,
        '-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-crf','14','-preset','slow','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709',
        '-colorspace','bt709','-color_range','tv','-c:a','copy','-movflags','+faststart',out],stdin=subprocess.PIPE)
    outside=0; touched=0
    for i,im in enumerate(frames()):
        L,a,b,C,h,m=masks(im)
        if m is None: enc.stdin.write(im.tobytes()); continue
        mu=m.astype(np.uint8); ps=cv2.GaussianBlur(mu.astype(np.float32),(0,0),1.5)
        inner=cv2.GaussianBlur(cv2.erode(mu,disc(DV)).astype(np.float32),(0,0),2)
        bg=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(21)); dk=np.maximum(bg-L,0)   # 21 px: also fills the wider, blurred grooves
        wl=smooth(dk,3,10)*inner                        # the engraved lines only (thin dark grooves inside the plate)
        L2=L+ALPHA*wl*dk                                # grooves lifted: same lines, less dark
        wg=ps*smooth(C,8,16)*smooth(h,66,74)*(1-smooth(h,112,120))*(1-wl)   # the gold surface; the lines keep their own colour   # gold pixels of the plate only (not silver, not skin)
        ar,br=a*cs-b*sn,a*sn+b*cs; a2=(a+wg*(ar-a))*(1-wg+wg*KC); b2=(b+wg*(br-b))*(1-wg+wg*KC)   # a touch more yellow
        o=np.clip(cv2.cvtColor(cv2.merge([np.float32(L2),np.float32(a2),np.float32(b2)]),cv2.COLOR_LAB2BGR)*255.0+0.5,0,255).astype(np.uint8)
        d=np.abs(o.astype(np.int16)-im.astype(np.int16)).max(2); outside+=int(((d>2)&(ps<0.001)).sum()); touched+=1
        enc.stdin.write(o.tobytes())
    enc.stdin.close(); enc.wait(); print('frames with the plate edited',touched,'| pixels changed outside the gold plate (must be 0):',outside,'|',out)
elif mode=='sheet':
    vid=f'{O}/{sys.argv[2]}'; want=[int(x) for x in sys.argv[3].split(',')]; A={}; B={}
    for i,im in enumerate(frames()):
        if i in want: A[i]=im.copy()
    for i,im in enumerate(frames(vid)):
        if i in want: B[i]=im.copy()
    REF='/root/.claude/uploads/4b2cba19-2b7c-5b69-876f-e326d34c8f06/eea1ed73-image.png'; ref=cv2.imread(REF); rm=np.load(f'{S}/m2/ref_plate.npy'); ys,xs=np.where(rm)
    rc=ref[max(0,ys.min()-40):ys.max()+40,max(0,xs.min()-40):xs.max()+40]; th=340; tiles=[]
    for i in want:
        L,a,b,C,h,m=masks(A[i])
        if m is None: continue
        ys,xs=np.where(m); cy,cx=int(ys.mean()),int(xs.mean()); r=int(max(ys.max()-ys.min(),xs.max()-xs.min())*0.6)
        y0,y1,x0,x1=max(0,cy-r),min(H,cy+r),max(0,cx-r),min(W,cx+r)
        pair=np.hstack([A[i][y0:y1,x0:x1],np.full((y1-y0,6,3),255,np.uint8),B[i][y0:y1,x0:x1]])
        t=cv2.resize(pair,(int(pair.shape[1]*th/pair.shape[0]),th),interpolation=cv2.INTER_CUBIC); cv2.putText(t,f'{i/24:.1f}s higgsfield | lines lighter',(6,22),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,255),2); tiles.append(t)
    r2=cv2.resize(rc,(int(rc.shape[1]*th/rc.shape[0]),th)); cv2.putText(r2,'your photo',(6,22),cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,255),2)
    Wt=max(t.shape[1] for t in tiles+[r2]); pad=lambda t: np.pad(t,((0,6),(0,Wt-t.shape[1]),(0,0)),constant_values=255)
    cv2.imwrite(f'{O}/sheet_{sys.argv[2]}.jpg',np.vstack([pad(r2)]+[pad(t) for t in tiles]),[cv2.IMWRITE_JPEG_QUALITY,86]); print('sheet ok')
elif mode=='apply_yuv':
    # Same edit, but done as a delta on the original YUV bytes: pixels outside the plate stay bit-exact, no colour shift anywhere.
    ALPHA,ROT,KC=float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]); out=f'{O}/{sys.argv[5]}'
    cs,sn=float(np.cos(np.radians(ROT))),float(np.sin(np.radians(ROT)))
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
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{W}x{H}','-r','24','-i','-','-i',AUD,
        '-map','0:v','-map','1:a','-c:v','libx264','-crf','14','-preset','slow','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709',
        '-colorspace','bt709','-color_range','tv','-c:a','copy','-movflags','+faststart',out],stdin=subprocess.PIPE)
    touched=0; outside=0
    for i,(Y,U,V) in enumerate(yuv_frames(SRC)):
        bgr=yuv2bgr(Y,U,V); L,a,b,C,h,m=masks(bgr*255.0)
        if m is None: enc.stdin.write(Y.tobytes()+U.tobytes()+V.tobytes()); continue
        mu=m.astype(np.uint8); ps=cv2.GaussianBlur(mu.astype(np.float32),(0,0),1.5)
        inner=cv2.GaussianBlur(cv2.erode(mu,disc(DV)).astype(np.float32),(0,0),2)
        bg=cv2.morphologyEx(L,cv2.MORPH_CLOSE,disc(21)); dk=np.maximum(bg-L,0)
        wl=smooth(dk,3,10)*inner; L2=L+ALPHA*wl*dk
        wg=ps*smooth(C,8,16)*smooth(h,66,74)*(1-smooth(h,112,120))*(1-wl)
        ar,br=a*cs-b*sn,a*sn+b*cs; a2=(a+wg*(ar-a))*(1-wg+wg*KC); b2=(b+wg*(br-b))*(1-wg+wg*KC)
        o=np.clip(cv2.cvtColor(cv2.merge([np.float32(L2),np.float32(a2),np.float32(b2)]),cv2.COLOR_LAB2BGR),0,1)
        w=np.maximum(ps,0); o=bgr+(o-bgr)*w[...,None]                       # nothing moves outside the plate
        y0,cb0,cr0=ycc(bgr); y1,cb1,cr1=ycc(o)
        dY=219*(y1-y0); dU=cv2.resize(224*(cb1-cb0),(W//2,H//2),interpolation=cv2.INTER_AREA); dV=cv2.resize(224*(cr1-cr0),(W//2,H//2),interpolation=cv2.INTER_AREA)
        Yn=np.clip(np.round(Y+dY),0,255).astype(np.uint8); Un=np.clip(np.round(U+dU),0,255).astype(np.uint8); Vn=np.clip(np.round(V+dV),0,255).astype(np.uint8)
        far=cv2.dilate(mu,np.ones((7,7),np.uint8))==0; outside+=int((Yn[far]!=Y[far]).sum()); touched+=1
        enc.stdin.write(Yn.tobytes()+Un.tobytes()+Vn.tobytes())
    enc.stdin.close(); enc.wait(); print('frames edited',touched,'| luma bytes changed away from the plate (must be 0):',outside,'|',out)
