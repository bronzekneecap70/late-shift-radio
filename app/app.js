/* 98.3 The Pine – The Late Shift with Ray Dean
 * Playback engine: YouTube songs + ElevenLabs voice clips, mixed like a 1990s FM station.
 * Songs play in two YouTube IFrame players ("decks") so one song can fade out while the next starts.
 */
"use strict";

const TICK_MS = 100;
const BACKSELL_SEC = 8;     // DJ starts talking this many seconds before a song ends
const DUCK_VOL = 20;        // song volume under the DJ (percent)
const RAMP_SEC = 1.5;       // song comes up to 100% over this time when the DJ stops
const POST_GAP = 0.3;       // DJ stops this many seconds before the vocals ("hitting the post")
const ABORT = Symbol("abort");
const BED_VOL = 0.22;       // music bed level under the DJ (0..1)

const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem("pine." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("pine." + k, JSON.stringify(v)); } catch (e) { /* private mode */ } },
};

const S = {
  show: null, manifest: null, rundown: [],
  playing: false, started: false, gen: 0, idx: 0,
  clockSec: 0, startSec: 0,
  media: new Set(),          // active Audio elements and decks, for pause/resume
  tickers: new Set(),
};

/* ---------------- time and waiting ---------------- */
let lastTick = performance.now();
setInterval(() => {
  const now = performance.now();
  const dt = Math.min(0.5, (now - lastTick) / 1000);
  lastTick = now;
  if (S.playing) S.clockSec += dt;
  for (const f of [...S.tickers]) f(dt);
  renderClock();
}, TICK_MS);

function until(cond, gen) {
  return new Promise((resolve, reject) => {
    const f = () => {
      if (gen !== S.gen) { S.tickers.delete(f); reject(ABORT); return; }
      if (S.playing && cond()) { S.tickers.delete(f); resolve(); }
    };
    S.tickers.add(f);
  });
}
function sleep(sec, gen) { let t = 0; return untilDt((dt) => (t += dt) >= sec, gen); }
function untilDt(step, gen) {
  return new Promise((resolve, reject) => {
    const f = (dt) => {
      if (gen !== S.gen) { S.tickers.delete(f); reject(ABORT); return; }
      if (S.playing && step(dt)) { S.tickers.delete(f); resolve(); }
    };
    S.tickers.add(f);
  });
}
/** Change a deck's volume from its current value to `to` over `sec` seconds (does not block). */
function fade(deck, to, sec, gen, then) {
  const from = deck.vol; let t = 0;
  const f = (dt) => {
    if (gen !== S.gen) { S.tickers.delete(f); return; }
    if (!S.playing) return;
    t += dt;
    const k = sec <= 0 ? 1 : Math.min(1, t / sec);
    deck.setVol(from + (to - from) * k);
    if (k >= 1) { S.tickers.delete(f); if (then) then(); }
  };
  S.tickers.add(f);
}

/** Fade an Audio element's volume (does not block). */
function fadeAudio(a, to, sec, gen, then) {
  const from = a.volume; let t = 0;
  const f = (dt) => {
    if (gen !== S.gen) { S.tickers.delete(f); return; }
    if (!S.playing) return;
    t += dt;
    const k = sec <= 0 ? 1 : Math.min(1, t / sec);
    try { a.volume = Math.max(0, Math.min(1, from + (to - from) * k)); } catch (e) {}
    if (k >= 1) { S.tickers.delete(f); if (then) then(); }
  };
  S.tickers.add(f);
}

/* ---------------- music beds under the talk ---------------- */
let bedTurn = 0;
function makeBed(gen) {
  const beds = S.manifest.beds;
  if (!beds || !beds.length || !store.get("beds", true)) return { start() {}, stop() {} };
  const m = beds[bedTurn++ % beds.length];
  const a = new Audio(m.file); a.loop = true; a.volume = 0; a.preload = "auto";
  let on = false;
  return {
    start() {
      if (on || gen !== S.gen) return; on = true;
      S.media.add(a);
      try { a.currentTime = Math.random() * Math.max(0, m.sec - 30); } catch (e) {}
      const p = a.play(); if (p && p.catch) p.catch(() => {});
      fadeAudio(a, BED_VOL, 2.0, gen);
    },
    stop(sec = 1.5) {
      if (!on) return; on = false;
      fadeAudio(a, 0, sec, gen, () => { a.pause(); S.media.delete(a); });
    },
  };
}

/* ---------------- YouTube decks ---------------- */
class Deck {
  constructor(elId) {
    this.elId = elId; this.player = null; this.vol = 100; this.state = -1;
    this.errorCode = 0; this.key = null; this.ready = new Promise((r) => (this._ready = r));
  }
  create() {
    this.player = new YT.Player(this.elId, {
      height: "200", width: "240",
      playerVars: { playsinline: 1, controls: 0, disablekb: 1, rel: 0, modestbranding: 1, fs: 0 },
      events: {
        onReady: () => this._ready(),
        onStateChange: (e) => { this.state = e.data; },
        onError: (e) => { this.errorCode = e.data || 1; },
      },
    });
  }
  setVol(v) { this.vol = Math.max(0, Math.min(100, v)); if (this.player && this.player.setVolume) this.player.setVolume(Math.round(this.vol)); }
  time() { try { return this.player.getCurrentTime() || 0; } catch (e) { return 0; } }
  dur() { try { return this.player.getDuration() || 0; } catch (e) { return 0; } }
  pause() { try { this.player.pauseVideo(); } catch (e) {} }
  resume() { try { if (this.key) this.player.playVideo(); } catch (e) {} }
  stop() { try { this.player.stopVideo(); } catch (e) {} this.key = null; S.media.delete(this); }
  cue(id) { this.errorCode = 0; this.state = -1; this.player.cueVideoById({ videoId: id, startSeconds: 0 }); }
  load(id) { this.errorCode = 0; this.state = -1; this.player.loadVideoById({ videoId: id, startSeconds: 0 }); }
}
const decks = [new Deck("deckA"), new Deck("deckB")];
let deckTurn = 0;
function freeDeck(busy) { const d = decks.find((x) => x !== busy && !x.key) || decks.find((x) => x !== busy); return d; }

function songIds(key) {
  const song = S.show.songs[key];
  const good = store.get("goodIds", {})[key];
  const ids = [...song.video_ids];
  if (good && ids.includes(good)) { ids.splice(ids.indexOf(good), 1); ids.unshift(good); }
  return ids;
}
function introFor(key) {
  const local = store.get("intros", {})[key];
  if (typeof local === "number") return local;
  const v = S.show.songs[key].intro_sec;
  return typeof v === "number" ? v : null;
}

/** Load a song on a deck and start it at `vol`. Tries each upload until one plays. */
async function startSong(key, deck, vol, gen) {
  for (const id of songIds(key)) {
    if (gen !== S.gen) throw ABORT;
    deck.key = key; deck.setVol(vol);
    if (S.playing) deck.load(id); else deck.cue(id);
    deck.setVol(vol);
    S.media.add(deck);
    let waited = 0, ok = false;
    try {
      await untilDt((dt) => {
        waited += dt;
        if (S.playing && waited > 3 && (deck.state === YT.PlayerState.CUED || deck.state === YT.PlayerState.PAUSED)) deck.player.playVideo();
        if (deck.errorCode) return true;
        if (deck.state === YT.PlayerState.PLAYING) { ok = true; return true; }
        return waited > 12;
      }, gen);
    } catch (e) { throw e; }
    if (ok) { const g = store.get("goodIds", {}); g[key] = id; store.set("goodIds", g); return true; }
    log(`Song "${S.show.songs[key].title}": upload ${id} failed (${deck.errorCode || "timeout"}). Trying next.`);
  }
  deck.key = null; S.media.delete(deck);
  log(`Song "${S.show.songs[key].title}" could not play. Skipping it.`);
  return false;
}

/* ---------------- voice clips ---------------- */
function clip(name) {
  const m = S.manifest[name];
  if (!m) { log("Missing audio: " + name); return null; }
  const a = new Audio(m.file);
  a.preload = "auto";
  a.dur = m.sec;
  return a;
}
function playClip(a, gen) {
  S.media.add(a);
  setOnAir(true);
  const p = a.play(); if (p && p.catch) p.catch(() => {});
  return until(() => a.ended || a.currentTime >= a.dur - 0.05, gen).finally(() => { S.media.delete(a); setOnAir(false); });
}

/* ---------------- the rundown ---------------- */
function itemName(it) {
  if (it.talk) return "talk_" + it.talk;
  if (it.commercial) return "spot_" + it.commercial;
  if (it.sweeper) return "sweeper_" + it.sweeper;
  if (it.jingle) return "jingle";
  return null;
}

async function runFrom(i) {
  const gen = S.gen;
  let ctx = {};
  try {
    for (; i < S.rundown.length; i++) {
      S.idx = i; store.set("idx", i);
      ctx = await runItem(i, ctx, gen);
    }
    let w = 0;
    await untilDt((dt) => (w += dt) > 25 || decks.every((d) => !d.key || d.state === YT.PlayerState.ENDED), gen);
    stopAll(); store.set("idx", 0);
    showNow("Off the air", "Thanks for listening. See y'all tomorrow night at eleven.");
    S.playing = false; updateButtons(); releaseWake();
  } catch (e) { if (e !== ABORT) { console.error(e); log("Error: " + e.message); } }
}

async function runItem(i, ctx, gen) {
  const it = S.rundown[i], next = S.rundown[i + 1];
  if (it.song) return runSong(it.song, ctx, next, gen);
  if (it.talk) return runTalk(it, ctx, next, gen);
  return runClipItem(it, ctx, next, gen);
}

function tailSecondsFor(next) {
  if (!next) return 0;
  if (next.talk && (next.over === "both" || next.over === "prev_end")) return BACKSELL_SEC;
  if (next.song) return 1.0;
  return 1.2;   // jingle, sweeper, commercial start just before the song ends
}

async function runSong(key, ctx, next, gen) {
  const song = S.show.songs[key];
  let deck;
  if (ctx.pre && ctx.pre.key === key && ctx.pre.started) deck = ctx.pre.deck;
  else {
    deck = (ctx.pre && ctx.pre.deck) || freeDeck(ctx.tail);
    if (ctx.tail) fade(ctx.tail, 0, 1.0, gen, () => ctx.tail.stop());
    const ok = await startSong(key, deck, 100, gen);
    if (!ok) return {};
  }
  showNow(`${song.artist}`, `"${song.title}"`);
  setMediaSession(song.title, song.artist);
  const tail = tailSecondsFor(next);
  await until(() => {
    const d = deck.dur();
    return deck.state === YT.PlayerState.ENDED || (d > 0 && deck.time() >= d - tail);
  }, gen);
  return { tail: deck };
}

async function runTalk(it, ctx, next, gen) {
  const a = clip("talk_" + it.talk);
  const t = S.show.talk[it.talk];
  if (t.clock) syncClock(t.clock);
  if (!a) return { tail: ctx.tail };
  const overPrev = it.over === "both" || it.over === "prev_end";
  const overNext = (it.over === "both" || it.over === "next_intro") && next && next.song;
  const tail = ctx.tail;
  const bed = makeBed(gen);

  if (tail) {
    if (overPrev) {
      fade(tail, DUCK_VOL, 1.0, gen, () => {
        const left = Math.max(0.5, tail.dur() - tail.time());
        fade(tail, 0, left, gen, () => { tail.stop(); bed.start(); });
      });
    } else {
      fade(tail, 0, 1.2, gen, () => tail.stop());
      await sleep(0.6, gen);
      bed.start();
    }
  } else bed.start();
  showNow("ON THE AIR", t.clock ? `Ray Dean & Lacey Rhodes · ${t.clock}` : "Ray Dean & Lacey Rhodes");
  setMediaSession("The Late Shift", "Ray Dean & Lacey Rhodes");

  if (!overNext) { await playClip(a, gen); bed.stop(1.2); return {}; }

  // Talk-up: start the next song under the DJ so the DJ ends just before the vocals.
  const key = next.song;
  const deck = freeDeck(tail);
  const intro = introFor(key);
  const pre = { key, deck, started: false };
  const done = playClip(a, gen);
  if (intro !== null && intro > 0.5) {
    const startAt = Math.max(0, a.dur - intro + POST_GAP);
    if (tail && tail === deck) { /* never reuse the deck that is still fading */ }
    await until(() => a.currentTime >= startAt || a.ended, gen);
    bed.stop(2.0);
    pre.started = await startSong(key, deck, DUCK_VOL, gen);
    // YouTube needs a moment to start. Move the song forward by that delay so the DJ still hits the post.
    const late = a.currentTime - startAt;
    if (pre.started && late > 0.4 && !a.ended) { try { deck.player.seekTo(late, true); } catch (e) {} }
  }
  await done;
  bed.stop(1.0);
  if (pre.started) fade(deck, 100, RAMP_SEC, gen);
  return { pre };
}

async function runClipItem(it, ctx, next, gen) {
  const a = clip(itemName(it));
  if (!a) return { tail: ctx.tail };
  const tail = ctx.tail;
  if (tail) fade(tail, 0, 1.0, gen, () => tail.stop());
  if (it.commercial) showNow("Commercial break", S.show.commercials[it.commercial].title);
  else if (it.jingle) showNow("98.3 The Pine", "Station ID");
  else showNow("98.3 The Pine", "Georgia's Country Night");
  await playClip(a, gen);
  return {};
}

/* ---------------- controls ---------------- */
function stopAll() {
  for (const m of [...S.media]) { if (m instanceof Deck) m.stop(); else { try { m.pause(); } catch (e) {} } }
  S.media.clear();
  decks.forEach((d) => { d.stop(); d.setVol(100); });
  setOnAir(false);
}
function jumpTo(i) {
  S.gen++;
  stopAll();
  i = Math.max(0, Math.min(S.rundown.length - 1, i));
  if (!S.playing) { S.playing = true; updateButtons(); requestWake(); }
  // Clock follows the item we jump to, if it has a time.
  runFrom(i);
}
function togglePlay() {
  if (!document.body.classList.contains("ready") || !S.show) { showNow("Tuning in…", "One moment, the radio is warming up."); return; }
  if (!S.started) { S.started = true; S.playing = true; startHiss(); requestWake(); updateButtons(); runFrom(S.idx); return; }
  S.playing = !S.playing;
  for (const m of S.media) { if (m instanceof Deck) (S.playing ? m.resume() : m.pause()); else (S.playing ? m.play().catch(() => {}) : m.pause()); }
  if (S.playing) { startHiss(); requestWake(); } else { pauseHiss(); releaseWake(); }
  updateButtons();
}
function skip() { if (!document.body.classList.contains("ready")) return; if (!S.started) { S.started = true; startHiss(); } jumpTo(S.idx + 1); }
function back() { if (!document.body.classList.contains("ready")) return; if (!S.started) { S.started = true; startHiss(); } jumpTo(S.idx - 1); }

/* ---------------- clock ---------------- */
function parseClock(s) {
  const m = /(\d+):(\d+)\s*(AM|PM)/i.exec(s); if (!m) return 0;
  let h = +m[1] % 12; if (m[3].toUpperCase() === "PM") h += 12;
  let sec = h * 3600 + +m[2] * 60;
  if (h < 12 && m[3].toUpperCase() === "AM") sec += 24 * 3600;   // after midnight = next day
  return sec;
}
function syncClock(label) {
  const want = parseClock(label) - S.startSec;
  if (S.clockSec < want) S.clockSec = want;
}
function renderClock() {
  if (!S.show) return;
  const t = Math.floor(S.startSec + S.clockSec) % (24 * 3600);
  let h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60);
  const ap = h >= 12 ? "PM" : "AM"; h = h % 12 || 12;
  const txt = `${h}:${String(m).padStart(2, "0")}`;
  for (const el of document.querySelectorAll(".clock-time")) el.textContent = txt;
  for (const el of document.querySelectorAll(".clock-ap")) el.textContent = ap;
}

/* ---------------- UI helpers ---------------- */
function setOnAir(on) { document.body.classList.toggle("onair", on); }
function showNow(a, b) { for (const el of document.querySelectorAll(".now-a")) el.textContent = a; for (const el of document.querySelectorAll(".now-b")) el.textContent = b; }
function updateButtons() {
  for (const el of document.querySelectorAll(".btn-play")) el.textContent = S.playing ? "❚❚" : "▶";
  document.body.classList.toggle("playing", S.playing);
}
function log(msg) { console.log(msg); const el = $("log"); if (el) { el.textContent = msg + "\n" + el.textContent; } }

/* ---------------- FM hiss ---------------- */
const hiss = new Audio("assets/hiss.mp3"); hiss.loop = true; hiss.volume = 0.35;
function startHiss() { if (store.get("hiss", true)) hiss.play().catch(() => {}); }
function pauseHiss() { hiss.pause(); }

/* ---------------- wake lock, media session ---------------- */
let wake = null;
async function requestWake() { try { if ("wakeLock" in navigator && !wake) { wake = await navigator.wakeLock.request("screen"); wake.addEventListener("release", () => (wake = null)); } } catch (e) {} }
function releaseWake() { try { if (wake) wake.release(); } catch (e) {} wake = null; }
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && S.playing) requestWake(); });
function setMediaSession(title, artist) {
  if (!("mediaSession" in navigator)) return;
  try {
    navigator.mediaSession.metadata = new MediaMetadata({ title, artist, album: "98.3 The Pine – The Late Shift", artwork: [{ src: "icons/icon-512.png", sizes: "512x512", type: "image/png" }] });
  } catch (e) {}
}
if ("mediaSession" in navigator) {
  try {
    navigator.mediaSession.setActionHandler("play", () => { if (!S.playing) togglePlay(); });
    navigator.mediaSession.setActionHandler("pause", () => { if (S.playing) togglePlay(); });
    navigator.mediaSession.setActionHandler("nexttrack", skip);
    navigator.mediaSession.setActionHandler("previoustrack", back);
  } catch (e) {}
}

/* ---------------- tools: intro tapping and song check ---------------- */
const tools = { key: null, deck: null };
function openTools() {
  if (S.playing) togglePlay();
  $("tools").hidden = false;
  const sel = $("tool-song"); sel.innerHTML = "";
  for (const [k, s] of Object.entries(S.show.songs)) {
    const o = document.createElement("option"); o.value = k;
    const v = introFor(k);
    o.textContent = `${s.artist} – ${s.title}  [intro: ${v === null ? "not set" : v.toFixed(1) + " s"}]`;
    sel.appendChild(o);
  }
}
function closeTools() { $("tools").hidden = true; S.gen++; stopAll(); tools.deck = null; S.playing = false; S.started = false; updateButtons(); }
async function toolPlay() {
  S.gen++; stopAll(); S.started = false; S.playing = true;
  const key = $("tool-song").value; tools.key = key; tools.deck = decks[0];
  $("tool-status").textContent = "Loading…";
  const ok = await startSong(key, decks[0], 100, S.gen).catch(() => false);
  $("tool-status").textContent = ok ? "Playing. Tap the big button when the singing starts." : "This song did not play.";
}
function toolMark() {
  if (!tools.deck || !tools.key) return;
  const t = Math.max(0, tools.deck.time() - 0.15);   // allow for reaction time
  const intros = store.get("intros", {}); intros[tools.key] = Math.round(t * 10) / 10; store.set("intros", intros);
  $("tool-status").textContent = `Saved: singing starts at ${intros[tools.key]} s.`;
  tools.deck.stop(); tools.deck = null; S.playing = false;
  openTools();
}
function toolExport() {
  const out = { intros: store.get("intros", {}), goodIds: store.get("goodIds", {}) };
  const txt = JSON.stringify(out, null, 1);
  $("tool-export").value = txt; $("tool-export").hidden = false;
  try { navigator.clipboard.writeText(txt); $("tool-status").textContent = "Copied. Paste it in a message to Claude, or into intros.json."; } catch (e) {}
}
async function toolCheckAll() {
  S.gen++; stopAll(); S.started = false; S.playing = true;
  const gen = S.gen; const deck = decks[1]; deck.player.mute();
  const report = [];
  for (const [k, s] of Object.entries(S.show.songs)) {
    $("tool-status").textContent = `Checking ${s.title}…`;
    let found = null;
    for (const id of s.video_ids) {
      deck.load(id);
      let w = 0;
      await untilDt((dt) => (w += dt) > 10 || deck.errorCode || deck.state === YT.PlayerState.PLAYING, gen).catch(() => {});
      if (deck.state === YT.PlayerState.PLAYING && !deck.errorCode) { found = id; break; }
      report.push(`${s.title}: ${id} error ${deck.errorCode || "timeout"}`);
    }
    if (found) { const g = store.get("goodIds", {}); g[k] = found; store.set("goodIds", g); report.push(`OK  ${s.title}: ${found}`); }
    else report.push(`FAIL ${s.title}: no upload plays`);
    deck.stop();
  }
  deck.player.unMute(); S.playing = false;
  $("tool-export").value = report.join("\n"); $("tool-export").hidden = false;
  $("tool-status").textContent = "Check done.";
}

/* ---------------- start up ---------------- */
async function boot() {
  const [show, manifest] = await Promise.all([
    fetch("show.json").then((r) => r.json()),
    fetch("audio/manifest.json").then((r) => r.json()).catch(() => ({})),
  ]);
  S.show = show; S.manifest = manifest; S.rundown = show.rundown;
  S.startSec = parseClock(show.start_clock);
  S.idx = Math.min(store.get("idx", 0), S.rundown.length - 1);
  if (S.idx > 0) { const back = S.rundown.slice(0, S.idx).filter((x) => x.song).length; showNow("Welcome back", `Resume at item ${S.idx + 1} of ${S.rundown.length} (${back} songs in). Press Back to start over.`); }
  else showNow("98.3 The Pine", "Press play to tune in");
  renderClock();

  $("btn-play").onclick = togglePlay; $("btn-skip").onclick = skip; $("btn-back").onclick = back;
  $("night-play").onclick = togglePlay; $("night-skip").onclick = skip; $("night-back").onclick = back;
  $("btn-night").onclick = () => document.body.classList.add("night");
  $("night").onclick = (e) => { if (e.target.id === "night" || e.target.classList.contains("night-exit")) document.body.classList.remove("night"); };
  const h = $("opt-hiss"); h.checked = store.get("hiss", true);
  h.onchange = () => { store.set("hiss", h.checked); if (h.checked && S.playing) startHiss(); else pauseHiss(); };
  const bd = $("opt-bed"); bd.checked = store.get("beds", true);
  bd.onchange = () => store.set("beds", bd.checked);
  $("btn-tools").onclick = openTools; $("tool-close").onclick = closeTools;
  $("tool-play").onclick = toolPlay; $("tool-mark").onclick = toolMark;
  $("tool-export-btn").onclick = toolExport; $("tool-check").onclick = toolCheckAll;
  $("tool-reset").onclick = () => { store.set("idx", 0); S.idx = 0; showNow("98.3 The Pine", "Show reset to the start"); };

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
}

window.onYouTubeIframeAPIReady = () => { decks.forEach((d) => d.create()); Promise.all(decks.map((d) => d.ready)).then(() => document.body.classList.add("ready")); };
boot();
