import os, sys, json, subprocess, urllib.request, whisper

def download_file(url, filename):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
    with urllib.request.urlopen(req) as resp, open(filename, 'wb') as out:
        out.write(resp.read())

payload = json.loads(os.environ.get("PAYLOAD", "{}"))
script_text = payload.get("script_text") or payload.get("voice_url", "")
clips = payload.get("clips", [])

subprocess.run(["python", "-m", "piper.download_voices", "en_US-ryan-high"], check=True)
p = subprocess.Popen(
    ["piper", "--model", "en_US-ryan-high.onnx", "--output_file", "voice.wav"],
    stdin=subprocess.PIPE
)
p.communicate(input=script_text.encode("utf-8"))
subprocess.run(["ffmpeg", "-y", "-i", "voice.wav", "voice.mp3"], check=True)

valid_clips = []
for i, url in enumerate(clips):
    if url and url.startswith("http"):
        fname = f"clip_{i}.mp4"
        try:
            download_file(url, fname)
            subprocess.run([
                "ffmpeg", "-y", "-i", fname, "-t", "6",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
                "-r", "30", "-an", "-c:v", "libx264", "-preset", "fast", f"norm_{i}.mp4"
            ], check=True)
            valid_clips.append(f"norm_{i}.mp4")
        except Exception as e:
            print(f"Clip {i} skipped: {e}")

with open("list.txt", "w") as f:
    for _ in range(3):
        for c in valid_clips:
            f.write(f"file '{c}'\n")

subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "bg.mp4"], check=True)

model = whisper.load_model("tiny.en")
result = model.transcribe("voice.mp3", word_timestamps=True)

def fmt_time(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int((t - int(t)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,85,&H0000FFFF,&H00000000,&H80000000,-1,0,1,5,2,5,50,50,50,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

with open("subs.ass", "w") as f:
    f.write(ass_header)
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            word_txt = w["word"].strip().upper()
            f.write(f"Dialogue: 0,{fmt_time(w['start'])},{fmt_time(w['end'])},Default,,0,0,0,,{word_txt}\n")

if os.path.exists("bgm.mp3"):
    subprocess.run([
        "ffmpeg", "-y", "-i", "bg.mp4", "-i", "voice.mp3", "-stream_loop", "-1", "-i", "bgm.mp3",
        "-filter_complex", "[2:a]volume=0.30[bgm];[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-vf", "ass=subs.ass,drawtext=text='@The0bscuraVauIt':fontcolor=white@0.8:fontsize=36:x=50:y=80",
        "-map", "0:v:0", "-map", "[aout]", "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac", "-shortest", "final_video.mp4"
    ], check=True)
else:
    subprocess.run([
        "ffmpeg", "-y", "-i", "bg.mp4", "-i", "voice.mp3",
        "-vf", "ass=subs.ass,drawtext=text='@The0bscuraVauIt':fontcolor=white@0.8:fontsize=36:x=50:y=80",
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "fast",
        "-c:a", "aac", "-shortest", "final_video.mp4"
    ], check=True)
