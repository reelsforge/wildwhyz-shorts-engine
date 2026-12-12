#!/usr/bin/env python3
"""Resolve Commons file titles to URLs, download, and build contact sheets for visual review.

usage:
  python3 prep.py search "tardigrade"          # list video hits with url/licence/size
  python3 prep.py get "File:X.webm" "File:Y.webm"   # download to footage/, print local paths
  python3 prep.py sheet <slug> <local1> <local2> ...  # 4 frames per clip into one sheet
"""
import json, os, sys, time, urllib.parse, urllib.request, hashlib, subprocess

ROOT = "/downloads/wwz"
UA = "WildWhyzShorts/1.0 (video research; contact ansaribilal1402@gmail.com)"
OK_LIC = ("cc0", "public domain", "cc by 2.0", "cc by 2.5", "cc by 3.0", "cc by 4.0", "pd")


def api(params, tries=4):
    u = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    last = None
    for i in range(tries):
        try:
            r = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"})
            return json.load(urllib.request.urlopen(r, timeout=45))
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise last


def info(titles):
    d = api({"action": "query", "format": "json", "titles": "|".join(titles),
             "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"})
    out = {}
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        if "imageinfo" not in p:
            continue
        ii = p["imageinfo"][0]
        em = ii.get("extmetadata", {})
        out[p["title"]] = {
            "url": ii["url"], "width": ii.get("width"), "height": ii.get("height"),
            "size": ii.get("size"), "mime": ii.get("mime"),
            "licence": em.get("LicenseShortName", {}).get("value", "?"),
            "artist": (em.get("Artist", {}).get("value", "") or "")[:120],
        }
    return out


def cmd_search(q):
    d = api({"action": "query", "format": "json", "generator": "search",
             "gsrsearch": q + " filetype:video", "gsrnamespace": "6", "gsrlimit": "15",
             "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata"})
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = p["imageinfo"][0]
        if not ii.get("mime", "").startswith("video"):
            continue
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "?")
        flag = "OK " if lic.lower() in OK_LIC else "   "
        print(f'{flag}{p["title"]}\n    {ii.get("width")}x{ii.get("height")} '
              f'{ii.get("size", 0)//1048576}MB {lic} | {ii["url"]}')


def cmd_get(titles):
    os.makedirs(os.path.join(ROOT, "footage"), exist_ok=True)
    meta = info(titles)
    for t in titles:
        m = meta.get(t)
        if not m:
            print("MISSING", t)
            continue
        key = hashlib.sha1(m["url"].encode()).hexdigest()[:12]
        ext = os.path.splitext(urllib.parse.urlparse(m["url"]).path)[1] or ".webm"
        local = os.path.join(ROOT, "footage", f"{key}{ext}")
        if not (os.path.exists(local) and os.path.getsize(local) > 10000):
            req = urllib.request.Request(m["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as r, open(local + ".part", "wb") as f:
                while True:
                    c = r.read(1 << 20)
                    if not c:
                        break
                    f.write(c)
            os.replace(local + ".part", local)
        print(json.dumps({"title": t, "local": local, "licence": m["licence"],
                          "res": f'{m["width"]}x{m["height"]}', "artist": m["artist"]}))


def cmd_sheet(slug, locals_):
    outdir = os.path.join(ROOT, "build", slug)
    os.makedirs(outdir, exist_ok=True)
    tiles = []
    for i, src in enumerate(locals_):
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", src], capture_output=True, text=True).stdout.strip() or 0)
        for j in range(4):
            t = max(0.0, d * (0.12 + 0.22 * j))
            p = os.path.join(outdir, f"f{i}_{j}.jpg")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", src,
                            "-frames:v", "1", "-vf", "scale=360:-2", p], capture_output=True)
            if os.path.exists(p):
                tiles.append(p)
    if not tiles:
        print("no frames")
        return
    sheet = os.path.join(outdir, "sheet.jpg")
    n = len(tiles)
    cols = 4
    rows = (n + cols - 1) // cols
    args = ["ffmpeg", "-y", "-v", "error"]
    for p in tiles:
        args += ["-i", p]
    filt = "".join(f"[{k}:v]" for k in range(n))
    filt += f"xstack=inputs={n}:layout=" + "|".join(
        f"{(k%cols)*360}_{(k//cols)*640}" for k in range(n)) + ":fill=black"
    args += ["-filter_complex", filt, sheet]
    subprocess.run(args, capture_output=True)
    print(sheet)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "search":
        cmd_search(sys.argv[2])
    elif cmd == "get":
        cmd_get(sys.argv[2:])
    elif cmd == "sheet":
        cmd_sheet(sys.argv[2], sys.argv[3:])
