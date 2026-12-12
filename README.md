# WildWhyz Shorts engine

Builds one WildWhyz YouTube Short from a written script, using only free tools and
licence-checked real footage. No API keys, no paid services, no LLM at runtime:
the script is written by the agent, everything after that is mechanical.

Replaces the pipeline that lived in `superz1402/clipforge` and died when that
GitHub account was suspended. That repo no longer exists (HTTP 404), which is why
the channel's daily queue stopped.

## What one Short costs you

About four minutes of machine time: narration synthesis (seconds), footage cut to
each beat (the slow part), captions burned, music mixed, final encode.

## Requirements

- `python3` with `edge-tts` (`pip install edge-tts`)
- `ffmpeg` + `ffprobe` built with `libx264`, `libass`, `loudnorm` (the usual static build has all three)
- a font for captions: any bold sans (the style asks for "Noto Sans")

Nothing else. No Pexels/Pixabay API key: footage URLs are read from the public
Pixabay search page in a browser and downloaded from the CDN, which needs no key.

## Run one Short from scratch

```bash
pip install edge-tts
mkdir -p ~/wwz && cd ~/wwz          # engine writes build/, footage/, music/, out/ under $ROOT
cp -r /path/to/wildwhyz-shorts-engine/* .
python3 engine.py specs/cheetah.json
# -> out/cheetah.mp4  (1080x1920, 30fps, H.264 + AAC, captions burned, -14 LUFS target)
```

`engine.py` prints the duration and path when it finishes. It caches every stage
(narration per sentence, per-beat video segments, the mixed audio), so a re-run
after an edit only redoes what changed. Delete `build/<slug>/` to force a full rebuild.

## The spec file

One JSON file per Short. Shape:

```json
{
  "slug": "cheetah",
  "voice": "en-US-GuyNeural",
  "rate": "+10%",
  "music": "https://assets.mixkit.co/music/148/148.mp3",
  "music_gain_db": -23,
  "beats": [
    {"sentences": ["Why can the fastest land animal only run for thirty seconds?"],
     "clips": [{"local": "/abs/path/clip.mp4", "start": 1.0}]}
  ],
  "title": "...", "description": "...", "tags": ["..."]
}
```

- A **beat** is one script beat: the sentences spoken over one set of shots. Every
  beat needs at least one clip, and the clip's on-screen time is exactly the beat's
  narration time, so picture and voice cannot drift apart.
- `clips[].local` uses a file already on disk; `clips[].url` downloads first.
- `clips[].start` is where to start inside the source clip. If the source is shorter
  than the beat, it loops rather than freezing.
- `weight` splits a beat across several clips (default 1 each).

## Writing the script (the part that is not mechanical)

The channel rules live in `RULES.md`. The short version:

- The first second plants a question in the viewer's head. Not a title card, not a greeting.
- The science has to actually be there, and the payoff has to land as a shock.
- End on a question the viewer can answer in a comment. Never a lecture-style summary.
- 40-55 seconds, roughly 110-135 words. Shortness is not the goal; holding attention is.

## Footage: sourcing and rights

`prep.py` does the licence work.

```bash
python3 prep.py search "cheetah"                 # Commons hits with licence + URL, OK flags
python3 prep.py get "File:Some clip.webm"        # download to footage/, prints licence + author
python3 sheets.py <topic> <clip> <clip> ...      # 2 frames per clip into one contact sheet
```

Pixabay route (preferred for live-action wildlife): open
`https://pixabay.com/videos/search/<term>/` in a browser, read the
`cdn.pixabay.com/video/.../*_large.mp4` URLs out of the page, then download them.
Pixabay Content License: commercial use, no attribution required. The page's card
text says when a clip is AI-generated: skip those, this channel uses real footage only.

Commons route (microscopy, NOAA, research footage): `prep.py` prints the licence per
file. Use CC0, public domain, or CC BY. Avoid CC BY-SA, which would put a
share-alike obligation on the video itself.

**Look at the frames before you cut.** `make_sheet.py` builds a grid of stills so you
can see whether the animal is actually legible and whether the shot matches the line
being spoken. A clip that is technically licensed but shows a brown blur is not footage.

## Captions and audio

- Captions are burned with libass: uppercase, three words per cue, white with a heavy
  outline, lower third. Cue times come from per-sentence TTS timing, split across the
  sentence by character weight. There are no word-level timings available from Edge
  TTS any more, so keep cues short.
- Music is mixed under the narration at `music_gain_db` (default -23 dB) with fades,
  then the whole mix is normalised to -14 LUFS.

## Quality gate before upload

1. `ffprobe` the output: 1080x1920, 30fps, duration 40-55s.
2. Loudness: `ffmpeg -i out/x.mp4 -af loudnorm=print_format=json -f null -` and read `input_i`. Aim for -15 to -13.
3. Dead air: `ffmpeg -i out/x.mp4 -af silencedetect=noise=-35dB:d=0.7 -f null -`. A pause of 0.7s or more mid-video is a defect.
4. Watch the frames: pull stills across the timeline and look at them. Captions must not
   cover the subject, and the shot must match the sentence.
5. Only then write the description and tags, and schedule.

## Upload

Not solved in this repo. YouTube Studio's file input rejects files staged from the
cloud browser ("File unreadable"), and the Data API needs the WildWhyz OAuth refresh
token, which lives in the vault and cannot be read out. The working route is a GitHub
Actions workflow with `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` and
`YOUTUBE_REFRESH_TOKEN` as repo secrets, uploading each rendered Short and setting
`publishAt` to 19:00 IST. Until that exists, uploads are manual.

## Layout

```
engine.py       script -> video
prep.py         Commons search/download with licence metadata
sheets.py       contact sheet per topic (Pixabay candidates)
make_sheet.py   contact sheet from local clip paths
specs/          one JSON per Short
TOPICS.md       the running topic list, what is used and what is next
LICENCES.md     per-clip provenance for everything already downloaded
RULES.md        the channel's creative rules, quoted from the owner
```

## Troubleshooting

**YouTube Studio says "File unreadable" right after the upload.** It is usually stale
text, not a failure. Wait about thirty seconds: the dialog then shows the video's
duration and the title field and Next button become usable, with the banner still on
screen. The real trap is the progress scrim. While the file is still processing the
form is dimmed, and clicks land on the scrim instead of the control, so a radio button
("No, it's not Made for Kids") silently does nothing. Check the control's state after
clicking, not just the click result, and wait until the duration is visible before
setting audience or visibility.

**The upload action refuses the file.** It has a 25 MiB cap. Keep renders well under
it (the default encode is ~3.2 Mbps, which is about 18 MB for 45 seconds). Drop the
bitrate rather than the resolution.

**The final encode dies with no error message.** The veryfast/x264 preset gets
OOM-killed on a small box. The default is ultrafast with a bitrate cap for that reason.
