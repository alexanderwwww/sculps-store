import cv2, numpy as np, subprocess, math, json, sys
U='/root/.claude/uploads/4b2cba19-2b7c-5b69-876f-e326d34c8f06'
OUT=__import__('os').environ.get('REEL_OUT','.')
W,H,FPS=1080,1920,30
# order exactly as Alex sent them: IMG_0599, IMG_0598, IMG_0597, IMG_0596, IMG_0549
SHOTS=[
 dict(name='0599_upright', f='651bc7e7-image.jpg', dur=2.0, c0=(585,770), c1=(598,758), z0=1.03, z1=1.08, seed=1),
 dict(name='0598_hearts2009', f='103719cb-image.jpg', dur=1.8, c0=(395,712), c1=(730,712), z0=1.03, z1=1.03, seed=2),
 dict(name='0597_925chrome', f='6bb266c6-image.jpg', dur=1.8, c0=(390,650), c1=(485,650), z0=1.03, z1=1.03, seed=3),
 dict(name='0596_ribbed', f='8fa97b48-image.jpg', dur=1.8, c0=(470,715), c1=(500,700), z0=1.03, z1=1.05, seed=4),
 dict(name='0549_goldtop', f='741301fa-image.png', dur=2.8, c0=(580,704), c1=(575,645), z0=1.03, z1=1.10, seed=5),
]
def ease(t): return t*t*(3-2*t)
def shake(t, seed):
    rng=np.random.default_rng(seed); fr=[0.37,0.71,1.13]; wt=[1,0.5,0.25]
    ph=rng.uniform(0,2*np.pi,(3,3))
    v=[sum(w*math.sin(2*math.pi*f*t+ph[k][i]) for i,(f,w) in enumerate(zip(fr,wt)))/1.75 for k in range(3)]
    return 3.5*v[0], 3.5*v[1], math.radians(0.18*v[2])
def render_shot(sh, writer, sheet):
    img=cv2.imread(f"{U}/{sh['f']}", cv2.IMREAD_COLOR)
    Hp,Wp=img.shape[:2]
    n=int(round(sh['dur']*FPS))
    def one(i_f):
        t=i_f/FPS; e=ease(min(max(i_f/max(1,n-1),0),1))
        z=sh['z0']+(sh['z1']-sh['z0'])*e
        cx=sh['c0'][0]+(sh['c1'][0]-sh['c0'][0])*e; cy=sh['c0'][1]+(sh['c1'][1]-sh['c0'][1])*e
        wh=Hp/z; ww=wh*W/H; s=wh/H
        dx,dy,th=shake(t, sh['seed'])
        # keep the rotated window inside the photo (margin covers shake + rotation)
        mx=ww/2+abs(math.sin(th))*wh/2+4; my=wh/2+abs(math.sin(th))*ww/2+4
        cx=min(max(cx+dx,mx),Wp-mx); cy=min(max(cy+dy,my),Hp-my)
        c,sn=math.cos(th)*s, math.sin(th)*s
        M=np.array([[c,-sn,cx-(c*W/2-sn*H/2)],[sn,c,cy-(sn*W/2+c*H/2)]],np.float64)
        return cv2.warpAffine(img,M,(W,H),flags=cv2.INTER_LANCZOS4|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT101).astype(np.float32)
    for i in range(n):
        fr=((one(i-0.25)+one(i)+one(i+0.25))/3).clip(0,255).astype(np.uint8)
        bl=cv2.GaussianBlur(fr,(0,0),1.0)
        fr=cv2.addWeighted(fr,1.30,bl,-0.30,0)
        writer.stdin.write(fr.tobytes())
        if i%10==0 or i==n-1: sheet.append((sh['name'],i,fr.copy()))
    return n
def main():
    name=sys.argv[1] if len(sys.argv)>1 else 'ring_reel_v1'
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
         '-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000',
         '-map','0:v','-map','1:a','-shortest','-c:v','libx264','-preset','slow','-crf','16','-profile:v','high','-pix_fmt','yuv420p',
         '-c:a','aac','-b:a','128k','-movflags','+faststart',f'{OUT}/{name}.mp4']
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    sheet=[]; total=0
    for sh in SHOTS: total+=render_shot(sh,p,sheet)
    p.stdin.close(); p.wait()
    print('frames',total,'seconds',round(total/FPS,2))
    # contact sheet of every 10th frame
    th=[cv2.resize(f,(216,384),interpolation=cv2.INTER_AREA) for _,_,f in sheet]
    cols=8; rows=math.ceil(len(th)/cols)
    cs=np.full((rows*394,cols*226,3),255,np.uint8)
    for k,t in enumerate(th):
        r,c=divmod(k,cols); cs[r*394:r*394+384,c*226:c*226+216]=t
    cv2.imwrite(f'{OUT}/{name}_sheet.jpg',cs,[cv2.IMWRITE_JPEG_QUALITY,88])
main()
