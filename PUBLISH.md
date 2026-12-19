# Change the show and publish again

## Change DJ lines, calls, or commercials
1. Open `show.json` in Notepad. Change the text. Save.
2. Double-click `build_show.bat`. Only the changed lines use ElevenLabs credits.
3. Publish (below).

## Add or change a song
1. In `show.json`, add the song under `"songs"` (artist, title, year, and `video_ids`: one or more official YouTube IDs).
2. Add `{ "song": "your_key" }` to `"rundown"` where you want it, and a talk part before it if you want.
3. Run `python build_voice.py app` (or `build_show.bat` if you added talk).
4. Publish (below). Then use **Tools > Intro times** in the app to set the new song's intro time.

## Save intro times from the app
1. In the app: **Tools > Copy intro times and results**.
2. Paste the text into a new file `intros.json` in this folder.
3. Run `python build_voice.py intros intros.json`, then publish.

## Publish
Easiest: ask Claude to publish the `late-shift-radio` folder to GitHub.

By hand (GitHub website): open https://github.com/bronzekneecap70/late-shift-radio, click **Add file > Upload files**,
drag in the files you changed (keep the same folders), and click **Commit changes**.
The site updates by itself in about 1 minute. Never upload `.env`.
