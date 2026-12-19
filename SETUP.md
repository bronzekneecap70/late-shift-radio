# Setup on your PC (one time)

1. Install Python: open a terminal (Windows key, type "terminal") and run:
   winget install Python.Python.3.12
2. Install ffmpeg:
   winget install Gyan.FFmpeg
3. Close the terminal and open a new one.
4. In File Explorer, open Documents\late-shift-radio. Copy ".env.example" and rename the copy to ".env".
   Open .env in Notepad and replace paste_your_key_here with your ElevenLabs API key. Save.
   (.env stays on your PC. It is not published.)
5. In the terminal, run:
   cd "$HOME\Documents\late-shift-radio"
   python build_voice.py voices
   python build_voice.py samples
6. Listen to the files in the samples folder.

# Make the custom voices (ElevenLabs website: Voices > Create a voice > Voice Design)
You need the Starter plan or higher (10 custom voice slots). This list uses 9.
Save each voice with the EXACT name in bold. End each description with "Studio quality."

STUDIO VOICES
Ray Dean:
  A warm, relaxed American man in his fifties with a gentle Southern Georgia accent. Deep, smooth
  baritone, close to the microphone, talking softly like a late-night country radio DJ. Friendly,
  unhurried, with a smile in his voice. Studio quality.

Lacey Rhodes:
  A warm, playful American woman in her late thirties with a soft Southern Georgia accent. Smooth,
  friendly radio co-host voice, close to the microphone, quick to laugh and tease, relaxed for late
  night. Studio quality.

Pine Announcer:
  A deep, booming American male radio station announcer in his forties. Rich low bass, polished
  and dramatic, like a 1990s FM radio station imaging voice. Studio quality.

Pine Commercial:
  An excited, fast-talking American man in his thirties with a light Southern accent. A loud,
  cheerful local radio commercial voice, like a used-truck lot ad. Studio quality.

CALLERS (the app adds the phone-line sound, so make them clean)
Caller Teresa:
  A sweet, slightly tired American woman in her thirties from small-town Georgia, with a strong
  Southern accent. Soft-spoken and a little shy, talking to a radio DJ late at night. Studio quality.

Caller Darlene:
  An excited, loud American woman in her forties with a thick rural Georgia accent. Squealing with
  joy, talking fast, laughing, because she just won a radio contest. Studio quality.

Caller Earl:
  A gravelly, friendly American trucker in his sixties with a thick Southern drawl. Loud, cheerful,
  a little hoarse from coffee and cigarettes. Studio quality.

Caller Monica:
  A calm, kind American woman in her late twenties with a light Georgia accent. A tired night-shift
  hospital worker on her break, gentle and warm. Studio quality.

Caller Linda:
  A funny, dry American woman in her fifties with a strong Southern accent. Teasing and sarcastic in
  a loving way, telling a story about her husband. Studio quality.

(Linda's husband has one short line far from the phone. He uses the standard voice "Eric", so he
needs no slot. One slot stays free for a retry.)
