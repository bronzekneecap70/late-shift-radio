#!/usr/bin/env python3
"""
build_voice.py - makes all voice audio for "98.3 The Pine - The Late Shift" from show.json.

Commands (run them in the late-shift-radio folder):
  python build_voice.py voices         List the voices in your ElevenLabs account.
  python build_voice.py count          Count the credits (characters) that a build will use.
  python build_voice.py samples        Make short test samples in the samples folder.
  python build_voice.py test NAME ...  Make test files of some talk parts (for example: test open request_teresa).
  python build_voice.py build          Make all show audio in app/audio (remakes only changed lines).
  python build_voice.py script         Write script.md (easy-to-read show script) from show.json.
  python build_voice.py app            Copy show.json into the app folder (after you change songs only).
  python build_voice.py intros FILE    Put intro times from the app's Tools > Copy into show.json.

Needs:
  - Python 3.9 or newer (no extra packages)
  - ffmpeg and ffprobe on PATH   (Windows: winget install Gyan.FFmpeg)
  - A file named .env in this folder with one line:  ELEVENLABS_API_KEY=your_key_here
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHOW = ROOT / "show.json"
CACHE = ROOT / "voice_cache"
OUT = ROOT / "app" / "audio"
SAMPLES = ROOT / "samples"
API = "https://api.elevenlabs.io/v1"

# ---------- sound chains (ffmpeg filters, before loudness) ----------
BROADCAST = ("highpass=f=80:poles=2,"
             "equalizer=f=135:t=o:w=1.0:g=3.5,"
             "equalizer=f=4000:t=o:w=1.2:g=3,"
             "acompressor=threshold=-26dB:ratio=6:attack=2:release=90:knee=4:makeup=8,"
             "alimiter=limit=0.89:attack=1:release=40:level=disabled")
CHAINS = {
    "dj":         (BROADCAST, -14),
    "announcer":  ("equalizer=f=100:t=o:w=1.0:g=2," + BROADCAST + ",aecho=0.8:0.6:45:0.12", -14),
    "commercial": (BROADCAST.replace("g=3,", "g=4.5,"), -14),
    # Telephone caller: narrow band, a little grit, as heard on a 1990s studio phone hybrid
    "phone":      ("highpass=f=320:poles=2,lowpass=f=3300:poles=2,equalizer=f=1700:t=o:w=1.2:g=5,"
                   "acompressor=threshold=-24dB:ratio=5:attack=3:release=100:makeup=6,"
                   "aresample=8000,aresample=44100,alimiter=limit=0.85:level=disabled", -16),
    # Second person in the room, far from the phone
    "phone_far":  ("highpass=f=400:poles=2,lowpass=f=3000:poles=2,aecho=0.7:0.5:25:0.3,"
                   "aresample=8000,aresample=44100", -22),
}
GAP_SAME = 0.35   # seconds between two lines of the same speaker
GAP_SWAP = 0.18   # seconds when the speaker changes (phone calls)


def die(msg):
    print("ERROR: " + msg)
    sys.exit(1)


def load_show():
    return json.loads(SHOW.read_text(encoding="utf-8"))


def api_key():
    key = os.environ.get("ELEVENLABS_API_KEY")
    env = ROOT / ".env"
    if not key and env.exists():
        raw = env.read_bytes()
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            text = raw.decode("utf-16")          # Notepad "Unicode" save
        else:
            text = raw.decode("utf-8-sig", errors="replace")  # removes a hidden BOM
        for line in text.splitlines():
            line = line.strip().strip("\ufeff")
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                name, val = line.split("=", 1)
                if name.strip().upper() == "ELEVENLABS_API_KEY":
                    key = val.strip().strip('"').strip("'")
            elif len(line) > 20 and " " not in line:   # the key alone on the line
                key = line
            if key:
                break
    if key and "paste_your_key_here" in key:
        key = None
    if not key:
        die("No API key. Make a file named .env in this folder with: ELEVENLABS_API_KEY=your_key")
    return key


def http(method, url, body=None, want_json=True):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"xi-api-key": api_key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:400]
        if e.code == 401:
            die("ElevenLabs did not accept the API key (401). Check the key in .env.\n" + detail)
        die(f"ElevenLabs error {e.code}: {detail}")
    return json.loads(raw) if want_json else raw


_voice_cache = None
def account_voices():
    global _voice_cache
    if _voice_cache is None:
        _voice_cache = http("GET", API + "/voices")["voices"]
    return _voice_cache


def voice_id(name):
    for v in account_voices():
        if v["name"].strip().lower() == name.strip().lower():
            return v["voice_id"]
    for v in account_voices():  # allow "Bill" to match "Bill - Wise, Mature"
        if v["name"].strip().lower().startswith(name.strip().lower()):
            return v["voice_id"]
    return None


def need_tools():
    for t in ("ffmpeg", "ffprobe"):
        if not shutil.which(t):
            die(f"{t} not found. On Windows run:  winget install Gyan.FFmpeg   then open a new terminal.")


def run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        die("ffmpeg failed:\n" + p.stderr[-1500:])
    return p


def duration(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return round(float(p.stdout.strip()), 3)


def tts(show, speaker, text, prev_text=None, next_text=None):
    """Return path of the raw ElevenLabs mp3 for this line (cached)."""
    v = show["voices"][speaker]
    vid = v.get("voice_id") or voice_id(v["name"])
    if not vid:
        die(f'Voice "{v["name"]}" (for {speaker}) is not in your account. Run: python build_voice.py voices')
    model = show["tts"]["model_id"]
    key = hashlib.sha1(json.dumps([vid, model, v["settings"], text], sort_keys=True).encode()).hexdigest()[:16]
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{speaker}_{key}.mp3"
    if f.exists():
        return f
    body = {"text": text, "model_id": model, "voice_settings": v["settings"]}
    if prev_text: body["previous_text"] = prev_text
    if next_text: body["next_text"] = next_text
    print(f"  ElevenLabs: {speaker}: {text[:60]}...")
    audio = http("POST", f'{API}/text-to-speech/{vid}?output_format={show["tts"]["output_format"]}', body, want_json=False)
    f.write_bytes(audio)
    return f


def process(src, dst, chain, pre=""):
    """Apply a sound chain + two-pass loudness normalization. Output: 44.1 kHz stereo WAV."""
    filt, lufs = CHAINS[chain]
    if pre:
        filt = pre + "," + filt
    ln = f"loudnorm=I={lufs}:TP=-1:LRA=7"
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", f"{filt},{ln}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    txt = p.stderr
    m = json.loads(txt[txt.rindex("{"): txt.rindex("}") + 1])
    ln2 = (f"{ln}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
           f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
         "-af", f"{filt},{ln2},aresample=44100", "-ac", "2", str(dst)])


def dialogue(show, lines):
    """One take for a whole block (ElevenLabs text-to-dialogue, eleven_v3).
    Consecutive lines of one speaker become one input, so a thought flows as one breath.
    Returns (mp3 path, voice segments, speaker of each input)."""
    inputs, spk_of = [], []
    for spk, text in lines:
        if spk_of and spk_of[-1] == spk:
            inputs[-1]["text"] += " " + text
        else:
            v = show["voices"][spk]
            vid = v.get("voice_id") or voice_id(v["name"])
            if not vid:
                die(f'Voice "{v["name"]}" (for {spk}) is not in your account. Run: python build_voice.py voices')
            inputs.append({"text": text, "voice_id": vid}); spk_of.append(spk)
    model = show["tts"].get("dialogue_model", "eleven_v3")
    key = hashlib.sha1(json.dumps([inputs, model], sort_keys=True).encode()).hexdigest()[:16]
    CACHE.mkdir(exist_ok=True)
    f, meta = CACHE / f"dlg_{key}.mp3", CACHE / f"dlg_{key}.json"
    if not (f.exists() and meta.exists()):
        print(f"  ElevenLabs dialogue: {len(inputs)} parts, {sum(len(i['text']) for i in inputs)} characters")
        res = http("POST", f'{API}/text-to-dialogue/with-timestamps?output_format={show["tts"]["output_format"]}',
                   {"inputs": inputs, "model_id": model})
        import base64
        f.write_bytes(base64.b64decode(res["audio_base64"]))
        meta.write_text(json.dumps(res.get("voice_segments", [])), encoding="utf-8")
    return f, json.loads(meta.read_text(encoding="utf-8")), spk_of


def render_lines(show, lines, dst_mp3, tmp, block=None):
    """One natural take, then the right sound for each speaker (studio mic or phone line)."""
    src, segs, spk_of = dialogue(show, lines)
    phone_starts = sorted(s["start_time_seconds"] for s in segs
                          if show["voices"][spk_of[s["dialogue_input_index"]]]["chain"] == "phone")
    chains = {}
    for s in segs:
        spk = spk_of[s["dialogue_input_index"]]
        chains.setdefault(show["voices"][spk]["chain"], []).append((s["start_time_seconds"], s["end_time_seconds"]))
    if len(chains) <= 1:
        chain = next(iter(chains)) if chains else show["voices"][spk_of[0]]["chain"]
        wav = Path(tmp) / "mix.wav"
        process(src, wav, chain)
    else:
        parts = []
        for i, (chain, spans) in enumerate(chains.items()):
            keep = "+".join(f"between(t,{max(0, a - 0.04):.3f},{b + 0.06:.3f})" for a, b in spans)
            pre = f"volume=0:enable='not({keep})'"
            out = Path(tmp) / f"grp{i}.wav"
            process(src, out, chain, pre)
            parts.append(out)
        wav = Path(tmp) / "mix.wav"
        args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        for p_ in parts:
            args += ["-i", str(p_)]
        args += ["-filter_complex", f"amix=inputs={len(parts)}:normalize=0:duration=longest,alimiter=limit=0.89:level=disabled",
                 str(wav)]
        run(args)
    finish_block(show, block or {}, wav, dst_mp3, tmp, phone_starts)


def render_lines_single(show, lines, dst_mp3, tmp):
    """lines: [[speaker, text], ...] -> one processed mp3 with natural gaps."""
    parts = []
    for i, (spk, text) in enumerate(lines):
        prev_t = lines[i - 1][1] if i > 0 and lines[i - 1][0] == spk else None
        next_t = lines[i + 1][1] if i + 1 < len(lines) and lines[i + 1][0] == spk else None
        raw = tts(show, spk, text, prev_t, next_t)
        wav = Path(tmp) / f"part{i:02d}.wav"
        process(raw, wav, show["voices"][spk]["chain"])
        if parts:
            gap = GAP_SAME if lines[i - 1][0] == spk else GAP_SWAP
            sil = Path(tmp) / f"gap{i:02d}.wav"
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
                 "-i", "anullsrc=r=44100:cl=stereo", "-t", str(gap), str(sil)])
            parts.append(sil)
        parts.append(wav)
    lst = Path(tmp) / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-b:a", "192k", str(dst_mp3)])


def all_blocks(show):
    """Yield (output_name, lines) for every voice item in the show."""
    for k, t in show["talk"].items():
        yield f"talk_{k}", t["lines"], t
    for k, c in show["commercials"].items():
        yield f"spot_{k}", c["lines"], {}
    for k, s in show["sweepers"].items():
        yield f"sweeper_{k}", s, {}


def build_jingle(show, tmp):
    voice = Path(tmp) / "id_voice.mp3"
    render_lines(show, show["jingle"]["voice"], voice, tmp)
    sting = ROOT / show["jingle"]["sting"]
    dst = OUT / "jingle.mp3"
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(sting), "-i", str(voice),
         "-filter_complex", "[0:a]volume=0.55[m];[1:a]adelay=900|900[v];"
         "[m][v]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-14:TP=-1",
         "-ar", "44100", "-b:a", "192k", str(dst)])
    return dst


def cmd_voices():
    vs = account_voices()
    print(f"{len(vs)} voices in your account:\n")
    for v in sorted(vs, key=lambda v: (v.get("category", ""), v["name"])):
        labels = v.get("labels") or {}
        desc = ", ".join(str(x) for x in (labels.get("gender"), labels.get("age"), labels.get("accent"),
                                           labels.get("description") or labels.get("descriptive")) if x)
        print(f'  {v["name"]:<28} {v.get("category",""):<12} {desc}')
    print('\nTo use a voice, put its name in show.json under "voices".')


def cmd_count():
    show = load_show()
    total = sum(len(t) for _, lines, _b in all_blocks(show) for _, t in lines)
    total += sum(len(t) for _, t in show["jingle"]["voice"])
    print(f"A full build from nothing uses about {total:,} credits (characters).")
    print("Lines that did not change are not made again, so later builds use fewer credits.")


def cmd_samples():
    need_tools()
    show = load_show()
    SAMPLES.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for role, names in show["sample_candidates"].items():
            for name in names:
                vid = voice_id(name)
                if not vid:
                    print(f'  (skip) "{name}" is not in your account')
                    continue
                tmp_show = json.loads(json.dumps(show))
                tmp_show["voices"]["_s"] = dict(show["voices"][role], name=name, voice_id=vid)
                out = SAMPLES / f"{role}_{name.replace(' ', '_')}.mp3"
                render_lines(tmp_show, [["_s", show["sample_text"][role]]], out, tmp)
                print(f"  made {out.relative_to(ROOT)}")
        out = SAMPLES / "caller_phone_Teresa.mp3"
        render_lines(show, show["talk"]["request_teresa"]["lines"][:4], out, tmp)
        print(f"  made {out.relative_to(ROOT)}")
    print("\nListen to the files in the samples folder.")


GEN = ROOT / "assets" / "gen"


def gen_sfx(show, name):
    """Short studio sound from ElevenLabs Sound Effects (cached), made quiet and clean."""
    spec = show["sound_design"]["sfx"][name]
    GEN.mkdir(parents=True, exist_ok=True)
    raw = GEN / f"sfx_{name}.mp3"
    if not raw.exists():
        print(f"  ElevenLabs sound effect: {name}")
        raw.write_bytes(http("POST", f"{API}/sound-generation",
                             {"text": spec["prompt"], "duration_seconds": spec["sec"], "prompt_influence": 0.6}, want_json=False))
    out = GEN / f"sfx_{name}.wav"
    if not out.exists():
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af",
             "highpass=f=60,loudnorm=I=-27:TP=-6,aresample=44100", "-ac", "2", str(out)])
    return out


def gen_beds(show):
    """Instrumental music beds from ElevenLabs Music, made into seamless loops in app/audio."""
    names = []
    sd = show["sound_design"]
    for b in sd["beds"]:
        GEN.mkdir(parents=True, exist_ok=True)
        raw = GEN / f"{b['name']}.mp3"
        if not raw.exists():
            print(f"  ElevenLabs music: {b['name']} ({b['sec']} s)")
            raw.write_bytes(http("POST", f"{API}/music",
                                 {"prompt": b["prompt"], "music_length_ms": int(b["sec"] * 1000),
                                  "model_id": sd.get("bed_model", "music_v1"), "force_instrumental": True}, want_json=False))
        dst = OUT / f"{b['name']}.mp3"
        L = duration(raw)
        x = 3.0                       # crossfade seconds for a seamless loop
        a0, a1 = x, L - x
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-filter_complex",
             f"[0:a]asplit=3[s1][s2][s3];"
             f"[s1]atrim={a0}:{a1},asetpts=N/SR/TB[body];"
             f"[s2]atrim={a1}:{L},asetpts=N/SR/TB,afade=t=out:d={x}[tail];"
             f"[s3]atrim=0:{x},asetpts=N/SR/TB,afade=t=in:d={x}[head];"
             f"[tail][head]amix=inputs=2:normalize=0[seam];[seam][body]concat=n=2:v=0:a=1,"
             f"lowpass=f=9000,loudnorm=I=-16:TP=-2,aresample=44100",
             "-ac", "2", "-b:a", "160k", str(dst)])
        names.append(b["name"])
    return names


def finish_block(show, block, wav, dst_mp3, tmp, phone_starts):
    """Add room tone and studio sounds, then write the mp3."""
    sd = show.get("sound_design", {})
    pre = [s for s in block.get("sfx", []) if s[1] == "start"]
    inputs, filt, n = ["-i", str(wav)], [], 1
    shift = 0.0
    if pre:
        shift = 0.7
    filt.append(f"[0:a]adelay={int(shift*1000)}|{int(shift*1000)}[v]")
    mix = ["[v]"]
    for name, _ in pre:
        inputs += ["-i", str(gen_sfx(show, name))]; filt.append(f"[{n}:a]anull[s{n}]"); mix.append(f"[s{n}]"); n += 1
    if phone_starts and "pickup" in sd.get("sfx", {}):
        t0 = max(0.0, phone_starts[0] + shift - 0.35)
        inputs += ["-i", str(gen_sfx(show, "pickup"))]
        filt.append(f"[{n}:a]adelay={int(t0*1000)}|{int(t0*1000)}[s{n}]"); mix.append(f"[s{n}]"); n += 1
    dur = duration(wav) + shift + 0.2
    db = sd.get("room_tone_db") if "lines" in block else None
    if db is not None:
        inputs += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anoisesrc=c=brown:r=44100:a=0.5:seed=3"]
        filt.append(f"[{n}:a]highpass=f=70,lowpass=f=1800,volume={db}dB,aformat=channel_layouts=stereo,"
                    f"afade=t=in:d=0.3,afade=t=out:st={max(0, dur - 0.3):.2f}:d=0.3[r]")
        mix.append("[r]"); n += 1
    filt.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=first,alimiter=limit=0.89:level=disabled[out]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(filt),
         "-map", "[out]", "-b:a", "192k", str(dst_mp3)])


def cmd_test():
    """python build_voice.py test request_teresa after_amazed  -> samples/test_*.mp3"""
    need_tools()
    show = load_show()
    SAMPLES.mkdir(exist_ok=True)
    names = sys.argv[2:] or ["open", "request_teresa"]
    with tempfile.TemporaryDirectory() as tmp:
        for n in names:
            block = show["talk"].get(n) or show["commercials"].get(n) or {}
            lines = block.get("lines")
            if not lines:
                print(f"  (skip) no talk part named {n}"); continue
            out = SAMPLES / f"test_{n}.mp3"
            render_lines(show, lines, out, tmp, block)
            print(f"  made {out.relative_to(ROOT)}")


def cmd_build():
    need_tools()
    show = load_show()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, lines, block in all_blocks(show):
            dst = OUT / f"{name}.mp3"
            render_lines(show, lines, dst, tmp, block)
            manifest[name] = {"file": f"audio/{name}.mp3", "sec": duration(dst)}
            print(f"  ok {name}  ({manifest[name]['sec']} s)")
        j = build_jingle(show, tmp)
        manifest["jingle"] = {"file": "audio/jingle.mp3", "sec": duration(j)}
        if "sound_design" in show:
            manifest["beds"] = [{"file": f"audio/{b}.mp3", "sec": duration(OUT / f"{b}.mp3")} for b in gen_beds(show)]
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    cmd_app()
    print(f"\nDone. {len(manifest)} files in app/audio. Next: publish (see PUBLISH.md).")


def cmd_app():
    shutil.copyfile(SHOW, ROOT / "app" / "show.json")
    print("Copied show.json to app/show.json")


def cmd_intros():
    if len(sys.argv) < 3:
        die("Use: python build_voice.py intros intros.json")
    data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))
    show = load_show()
    n = 0
    for k, v in data.get("intros", {}).items():
        if k in show["songs"]:
            show["songs"][k]["intro_sec"] = v; show["songs"][k]["intro_checked"] = True; n += 1
    for k, vid in data.get("goodIds", {}).items():
        ids = show["songs"].get(k, {}).get("video_ids")
        if ids and vid in ids:
            ids.remove(vid); ids.insert(0, vid)
    SHOW.write_text(json.dumps(show, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {n} intro times in show.json")
    cmd_app()


def cmd_script():
    show = load_show()
    out = [f'# {show["station"]} – {show["show"]}', f'Show night: {show["show_night"]}', ""]
    names = {"ray": "RAY", "lacey": "LACEY", "announcer": "ANNOUNCER", "commercial": "COMMERCIAL VOICE"}
    for item in show["rundown"]:
        if "song" in item:
            s = show["songs"][item["song"]]
            out.append(f'**SONG: {s["artist"]} – "{s["title"]}" ({s["year"]})**\n')
        elif "talk" in item:
            t = show["talk"][item["talk"]]
            out.append(f'### {t.get("clock", "Talk")} – {item["talk"]}')
            for spk, text in t["lines"]:
                out.append(f'- **{names.get(spk, spk.upper() + " (phone)")}:** {text}')
            out.append("")
        elif "commercial" in item:
            c = show["commercials"][item["commercial"]]
            out.append(f'### COMMERCIAL: {c["title"]}')
            out += [f"- {t}" for _, t in c["lines"]] + [""]
        elif "sweeper" in item:
            out.append(f'*SWEEPER: {show["sweepers"][item["sweeper"]][0][1]}*\n')
        elif "jingle" in item:
            out.append("*JINGLE: station ID*\n")
    (ROOT / "script.md").write_text("\n".join(out), encoding="utf-8")
    print("Wrote script.md")


if __name__ == "__main__":
    cmds = {"voices": cmd_voices, "count": cmd_count, "samples": cmd_samples,
            "build": cmd_build, "script": cmd_script, "app": cmd_app, "intros": cmd_intros,
            "test": cmd_test}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        sys.exit(0)
    cmds[sys.argv[1]]()
