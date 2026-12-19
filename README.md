# 98.3 The Pine – The Late Shift with Ray Dean

A web app that sounds like a late-night country FM station in Middle Georgia, on a Friday night in October 2000.
The station, the DJs, the callers, and the businesses are fictional.

- **Listen:** https://bronzekneecap70.github.io/late-shift-radio/
- Songs play from the official YouTube uploads (YouTube IFrame Player API). No songs are downloaded or stored here.
- Voices: ElevenLabs, processed with ffmpeg to sound like an FM broadcast.

## Files
| File | What it is |
|---|---|
| `show.json` | The whole show: songs, YouTube IDs, intro times, DJ lines, order |
| `build_voice.py` | Makes all voice audio again from `show.json` (needs your ElevenLabs key in `.env`) |
| `build_show.bat` | Double-click on Windows to run the full voice build |
| `app/` | The website (this folder is what GitHub Pages publishes) |
| `script.md` | Easy-to-read script, made from `show.json` |

See `PUBLISH.md` for how to change lines or songs and publish again.
