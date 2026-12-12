#!/usr/bin/env python3
"""Upload one WildWhyz Short to YouTube and schedule it.

Reads credentials from the environment (GitHub Actions secrets), never from a file:
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN

Usage:
  python3 upload_short.py --file out/cheetah.mp4 \
      --title "..." --description-file desc.txt \
      --tags "cheetah,animal facts" --publish-at 2026-12-14T19:00:00+05:30

Exit codes: 0 uploaded, 2 config/argument problem, 3 API refusal.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
API = "https://www.googleapis.com/youtube/v3"


def env(name):
    v = os.environ.get(name, "").strip()
    if not v:
        sys.exit(f"missing environment variable {name}")
    return v


def access_token():
    body = urllib.parse.urlencode({
        "client_id": env("YOUTUBE_CLIENT_ID"),
        "client_secret": env("YOUTUBE_CLIENT_SECRET"),
        "refresh_token": env("YOUTUBE_REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as e:
        sys.exit(f"token exchange refused: {e.code} {e.read()[:300]!r}")


def api_get(path, token, params):
    url = f"{API}/{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def resumable_upload(path, token, metadata):
    size = os.path.getsize(path)
    start = urllib.request.Request(
        UPLOAD_URL + "?uploadType=resumable&part=snippet,status",
        data=json.dumps(metadata).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(start, timeout=60) as r:
            session = r.headers["Location"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        sys.exit(f"upload init refused: {e.code} {body[:800]}\nmetadata sent: {json.dumps(metadata)[:800]}")

    sent = 0
    with open(path, "rb") as f:
        while sent < size:
            chunk = f.read(8 * 1024 * 1024)
            req = urllib.request.Request(
                session, data=chunk, method="PUT",
                headers={
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {sent}-{sent + len(chunk) - 1}/{size}",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    if r.status in (200, 201):
                        return json.load(r)
            except urllib.error.HTTPError as e:
                if e.code == 308:      # resume incomplete, keep sending
                    sent += len(chunk)
                    continue
                sys.exit(f"upload refused: {e.code} {e.read()[:400]!r}")
            sent += len(chunk)
    raise RuntimeError("upload ended without a response body")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--description-file", required=True)
    ap.add_argument("--tags", default="")
    ap.add_argument("--publish-at", required=True, help="RFC3339 with offset, e.g. 2026-12-14T19:00:00+05:30")
    ap.add_argument("--category", default="15", help="15 = Pets & Animals")
    ap.add_argument("--privacy", default="private",
                    help="private + publishAt = scheduled; do not use public")
    ap.add_argument("--channel-id", default="",
                    help="if set, refuse to upload unless the token belongs to this channel")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        sys.exit(f"no such file: {args.file}")
    token = access_token()

    mine = api_get("channels", token, {"part": "id,snippet", "mine": "true"})
    items = mine.get("items", [])
    if not items:
        sys.exit("token has no channel")
    ch = items[0]
    print(f"token belongs to: {ch['snippet']['title']} ({ch['id']})")
    if args.channel_id and ch["id"] != args.channel_id:
        sys.exit(f"wrong channel: expected {args.channel_id}")

    description = open(args.description_file, encoding="utf-8").read()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    metadata = {
        "snippet": {
            "title": args.title[:100],
            "description": description[:5000],
            "tags": tags,
            "categoryId": args.category,
        },
        "status": {
            "privacyStatus": args.privacy,
            "publishAt": args.publish_at,
            "selfDeclaredMadeForKids": False,
        },
    }
    print(f"uploading {args.file} ({os.path.getsize(args.file)} bytes) scheduled for {args.publish_at}")
    res = resumable_upload(args.file, token, metadata)
    print(json.dumps({"id": res.get("id"), "url": f"https://youtube.com/shorts/{res.get('id')}",
                      "status": res.get("status", {}).get("uploadStatus"),
                      "publishAt": res.get("status", {}).get("publishAt")}, indent=1))


if __name__ == "__main__":
    main()
