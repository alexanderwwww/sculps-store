#!/usr/bin/env python3
"""transcribe.py: hear a reel, not just see it.

  python3 tools/reel-reader/transcribe.py <url | video.mp4> [outDir] [--model base|small|tiny] [--frames 4]

1. Gets the video WITH audio into outDir/video.mp4:
   - a local file path is used as is;
   - YouTube / TikTok / X / most sites: yt-dlp;
   - Instagram: yt-dlp first; this container gets HTTP 429 from Instagram, so it then asks Alex's Chrome over the
     daytrader line (ONE background tab, never fronted, closed after): it reads the progressive mp4 URL
     ("video_versions") from the reel page, and the CDN file itself is downloaded here (public signed URL, has audio).
2. Transcribes it locally with faster-whisper on CPU (int8). base by default: about 15 s for a 100 s reel on 4 cores.
3. Writes outDir/transcript.txt (plain), outDir/transcript.srt (timed) and frames every N seconds (frame-NN.jpg),
   so the on-screen text and the spoken words sit side by side.

REEL_VIA_CHROME=1 skips yt-dlp for Instagram and goes straight to Chrome (used to test that path).
Installs: pip install --break-system-packages faster-whisper   (yt-dlp and ffmpeg already present).
Tested 2026-11-24 on instagram.com/reel/DgI6OW-S4oR (bennnytrades, 103 s): download via the line, transcript OK.
"""
import json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LINE = os.environ.get("AGENT_LINE", "https://daytrader.gardenbuddystore.workers.dev/agent")


def line(cmd, wait=25):
    req = urllib.request.Request(f"{LINE}/cmd?wait={min(wait, 25)}", data=json.dumps(cmd).encode(),
                                 headers={"content-type": "application/json", "user-agent": "reel-reader"})
    c = json.load(urllib.request.urlopen(req, timeout=wait + 10))
    if c.get("result"):
        return c["result"]
    end = time.time() + wait
    while time.time() < end:
        r = json.load(urllib.request.urlopen(f"{LINE}/result?id={c['id']}&wait=20", timeout=30))
        if r.get("result"):
            return r["result"]
    return {"timeout": True}


def ig_via_chrome(url, out):
    """One background tab in Alex's Chrome: read the mp4 URL, close the tab. Read-only."""
    o = line({"type": "open", "url": url, "active": False})
    tab = (o.get("opened") or {}).get("id")
    if not tab:
        raise RuntimeError(f"line could not open a tab: {o}")
    try:
        js = ("(()=>{const h=document.documentElement.outerHTML;"
              "const m=[...h.matchAll(/\"video_versions\":\\[\\{[^\\]]*?\"url\":\"([^\"]+)\"/g)].map(x=>JSON.parse('\"'+x[1]+'\"'));"
              "const d=document.querySelector('meta[property=\"og:description\"]');"
              "return JSON.stringify({u:m[0]||null,og:d&&d.content})})()")
        v = None
        for _ in range(8):  # the page needs a few seconds to carry the data
            time.sleep(3)
            r = line({"type": "eval", "tab": tab, "js": js})
            try:
                v = json.loads(r.get("value") or "null")
            except Exception:
                v = None
            if v and v.get("u"):
                break
    finally:
        line({"type": "close", "tab": tab})
    if not v or not v.get("u"):
        raise RuntimeError("no video URL on the reel page (login wall or page changed)")
    if v.get("og"):
        open(os.path.join(out, "caption.txt"), "w").write(v["og"])
    dst = os.path.join(out, "video.mp4")
    urllib.request.urlretrieve(v["u"], dst)
    return dst


def fetch(src, out):
    if os.path.isfile(src):
        return src
    dst = os.path.join(out, "video.mp4")
    if os.path.isfile(dst) and os.path.getsize(dst) > 0:
        return dst
    if "instagram.com" in src and os.environ.get("REEL_VIA_CHROME"):
        return ig_via_chrome(src, out)
    r = subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "b[acodec!=none]/bv*+ba/b", "--merge-output-format", "mp4",
                        "-o", dst, src], capture_output=True, text=True, timeout=180)
    if r.returncode == 0 and os.path.isfile(dst):
        return dst
    if "instagram.com" in src:
        print(f"yt-dlp failed ({(r.stderr or '').strip().splitlines()[-1:]}); using Alex's Chrome over the line", file=sys.stderr)
        return ig_via_chrome(src, out)
    raise RuntimeError(f"download failed: {r.stderr.strip()[-300:]}")


def srt_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int((s % 1) * 1000):03d}"


def main():
    args = sys.argv[1:]
    model, frames_gap = "base", 4
    if "--model" in args:
        i = args.index("--model"); model = args[i + 1]; del args[i:i + 2]
    if "--frames" in args:
        i = args.index("--frames"); frames_gap = float(args[i + 1]); del args[i:i + 2]
    if not args:
        print(__doc__); sys.exit(2)
    src = args[0]
    rid = (re.search(r"/(?:reel|reels|p|tv|shorts|video)/([A-Za-z0-9_-]+)", src) or re.search(r"v=([A-Za-z0-9_-]+)", src))
    out = args[1] if len(args) > 1 else os.path.join("/tmp", "reels", rid.group(1) if rid else str(int(time.time())))
    os.makedirs(out, exist_ok=True)
    video = fetch(src, out)
    has_audio = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name",
                                "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip()
    if frames_gap > 0:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps=1/{frames_gap},scale=360:-1",
                        os.path.join(out, "frame-%02d.jpg")], check=False)
    if not has_audio:
        open(os.path.join(out, "transcript.txt"), "w").write("(no audio track)\n")
        print(json.dumps({"out": out, "audio": False})); return
    from faster_whisper import WhisperModel
    t0 = time.time()
    wm = WhisperModel(model, device="cpu", compute_type="int8")
    segs, info = wm.transcribe(video, vad_filter=True, beam_size=1)
    segs = list(segs)
    txt = " ".join(s.text.strip() for s in segs).strip()
    open(os.path.join(out, "transcript.txt"), "w").write(txt + "\n")
    with open(os.path.join(out, "transcript.srt"), "w") as f:
        for i, s in enumerate(segs, 1):
            f.write(f"{i}\n{srt_time(s.start)} --> {srt_time(s.end)}\n{s.text.strip()}\n\n")
    print(json.dumps({"out": out, "audio": True, "language": info.language, "seconds": round(info.duration, 1),
                      "segments": len(segs), "model": model, "took_s": round(time.time() - t0, 1)}))
    print(txt[:1500])


if __name__ == "__main__":
    main()
