#!/usr/bin/env python3
"""Download Pixabay candidates (small previews) and build a contact sheet per topic."""
import json, os, subprocess, sys, urllib.request

ROOT = "/downloads/wwz"
UA = "Mozilla/5.0"


def dl(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 5000:
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
            while True:
                c = r.read(1 << 20)
                if not c:
                    break
                f.write(c)
        os.replace(path + ".part", path)
        return True
    except Exception as e:
        print("  dl fail", url, e)
        return False


def sheet(topic, items, n=6, frames=2):
    outdir = os.path.join(ROOT, "build", "_inspect", topic)
    os.makedirs(outdir, exist_ok=True)
    tiles = []
    for i, it in enumerate(items[:n]):
        small = it["url"].replace("_large.mp4", "_small.mp4")
        p = os.path.join(outdir, f"c{i}.mp4")
        if not dl(small, p):
            continue
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip() or 0)
        for j in range(frames):
            t = max(0.0, d * (0.2 + 0.4 * j))
            jp = os.path.join(outdir, f"c{i}_{j}.jpg")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", p,
                            "-frames:v", "1", "-vf", "scale=300:-2", jp], capture_output=True)
            if os.path.exists(jp):
                tiles.append(jp)
    if not tiles:
        print("no tiles", topic)
        return
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    args = ["ffmpeg", "-y", "-v", "error"]
    for t in tiles:
        args += ["-i", t]
    filt = "".join(f"[{k}:v]" for k in range(len(tiles)))
    filt += f"xstack=inputs={len(tiles)}:layout=" + "|".join(
        f"{(k % cols) * 300}_{(k // cols) * 540}" for k in range(len(tiles))) + ":fill=black"
    args += ["-filter_complex", filt, os.path.join(outdir, "sheet.jpg")]
    subprocess.run(args, capture_output=True)
    print(topic, "->", os.path.join(outdir, "sheet.jpg"))
    for i, it in enumerate(items[:n]):
        print(f"  {i}: {it['title']}")


if __name__ == "__main__":
    for topic in sys.argv[1:]:
        with open(f"/tmp/pb/{topic}.json") as f:
            items = json.load(f)
        sheet(topic, items)
