# 98.3 The Pine – The Late Shift: project status (December 19, 2026)

## Where things are
- **Live app:** https://bronzekneecap70.github.io/late-shift-radio/
- **GitHub repo:** https://github.com/bronzekneecap70/late-shift-radio (public; GitHub Pages publishes the `app/` folder with GitHub Actions)
- **PC folder:** `C:\Users\rynka\Documents\late-shift-radio` (has `.env` with the ElevenLabs key; never publish it)
- **Show data:** `show.json` (songs, YouTube IDs, intro times, all talk, rundown, voices, sound design)
- **Voice build:** `build_voice.py` (Python 3.12 + ffmpeg on the PC). Double-click `build_show.bat` for a full build. Only changed parts use credits (cache in `voice_cache/`).

## How the show is made
- Show night: Friday, October 27, 2000, Middle Georgia (all songs on the list were out by then). No politics.
- Hosts: Ray Dean and co-host Lacey Rhodes. Callers: Teresa, Darlene (wins Jamboree tickets), Earl, Monica, Linda (+ husband). Ads: Hardin's Tire & Lube, Big Pine Catfish House. All fictional.
- 19 songs from official YouTube "Topic" uploads (studio audio), with backup IDs. All 19 first choices passed the embed check.
- Voices: ElevenLabs Starter plan. 9 designed voices (Ray Dean, Lacey Rhodes, Pine Announcer, Pine Commercial, Caller Teresa/Darlene/Earl/Monica/Linda); Linda's husband uses the standard voice "Eric".
- Each talk part is one ElevenLabs text-to-dialogue take (eleven_v3) with performance tags like [laughs]. Callers get a phone-line filter by the voice segment times.
- Sound: FM broadcast chain (HPF 80 Hz, +3.5 dB at 135 Hz, +3 dB at 4 kHz, fast compression, limiter, -14 LUFS), room tone, studio sounds (mug, chair, paper, phone pickup), three ElevenLabs Music beds under the talk.
- App: two YouTube decks for talk-ups (song at 20% under the DJ, up to 100% over 1.5 s) and back-sells (song down to 20%, DJ over the last 8 s), sweepers, jingles, commercials, FM hiss (switch), music bed (switch), clock from 11:02 PM, ON AIR light, Night Mode, wake lock, PWA, Tools (intro tapping, song check).

## Open items (to improve later)
1. **Intro times not set.** Use Tools > Intro times in the app, then Copy, then `python build_voice.py intros intros.json`, then publish. Until then, songs start after the DJ stops.
2. **Phone not tested.** Test on the Samsung: install to home screen, play, and test screen-off. Expected: YouTube songs stop when the screen is off; Night Mode keeps it on.

## Publish changes
Ask Claude to publish the PC folder to the GitHub repo, or follow `PUBLISH.md`.
