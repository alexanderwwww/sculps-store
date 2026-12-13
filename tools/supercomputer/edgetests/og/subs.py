import subprocess, time, os, sys
os.chdir('/tmp/claude-0/s/243845055370/scratchpad/og/vtt')
ids=sys.argv[1:]
for id in ids:
    for attempt in range(6):
        if any(f.startswith(id) and f.endswith('.vtt') for f in os.listdir('.')): break
        c=['web_safari','mweb','web','tv','web_embedded','android'][attempt]
        r=subprocess.run(['python3','-m','yt_dlp','--js-runtimes','node','--extractor-args',f'youtube:player_client={c}','--ignore-no-formats-error','--skip-download','--write-auto-subs','--write-subs','--sub-langs','en.*,en','--sub-format','vtt','-o','%(id)s',f'https://www.youtube.com/watch?v={id}'],capture_output=True,text=True)
        time.sleep(4)
    print(id, any(f.startswith(id) for f in os.listdir('.')))
