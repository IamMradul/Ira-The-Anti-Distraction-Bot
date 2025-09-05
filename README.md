## Ira – The Anti‑Distraction Bot (Desktop Study Companion)

Ira is a Windows desktop study companion that helps you stick to focus sessions, take structured breaks, and stay hydrated. It speaks motivating prompts using Edge TTS, shows a modern Tkinter UI, tracks progress with a color bar, and can use your webcam to detect if you leave your seat and remind you to return.

### Key Features
- Focus/break timers with proven techniques: Pomodoro (25/5), 52/17, 90/20 (auto‑selects based on session length)
- Spoken prompts via Edge TTS with audio caching for instant playback
- Hydration and distraction reminders at smart intervals
- Optional motion sensor: detects presence via webcam (MediaPipe + OpenCV) and pauses/resumes accordingly
- Night mode (auto 7PM–6AM) and manual toggle
- Minimal modern UI with live clock and progress bar (accent = focus, red = break)
- Session report appended to `study_report.txt`

---

### Requirements
- Windows 10/11
- Python 3.10+ (recommended)
- Internet connection (for Edge TTS voice synthesis)
- FFmpeg (required by pydub)

Python packages:
- `edge-tts`
- `pydub`
- `Pillow`
- `opencv-python`
- `mediapipe`

Install FFmpeg (once):
- Download FFmpeg from `https://www.gyan.dev/ffmpeg/builds/` (Release full) and add `bin` folder to your PATH, or place `ffmpeg.exe` alongside Python.

Install Python dependencies:
```bash
pip install edge-tts pydub Pillow opencv-python mediapipe
```

---

### Project Structure (folder)
- `main.py`: Application entry, UI, timers, audio generation/cache, motion detection
- `audio_cache/`: Pre‑generated and cached Edge TTS MP3s
- `dark_monday/`: Custom font and assets for day label
- `Ira Sensei.jpg`: Character image shown in the UI
- `study_report.txt`: Session reports are appended here

---

### Configuration (important)
This project uses a few absolute paths by default. Update them if your folder is different.

Open `main.py` and review these constants/paths:
- `AUDIO_CACHE_DIR` (default):
  ```python
  AUDIO_CACHE_DIR = "D:\\Project\\Ira_The Anti-Distraction Bot\\audio_cache"
  ```
  Change to your local absolute path to `audio_cache/`, or ensure that directory exists.

- Character image path (used in the UI):
  ```python
  img_path = "D:\\Project\\Ira_The Anti-Distraction Bot\\Ira Sensei.jpg"
  ```
  Update if you relocate the image.

- Study report path (append‑only log):
  ```python
  with open("D:\\Project\\Ira_The Anti-Distraction Bot\\study_report.txt", "a", encoding="utf-8") as f:
  ```
  Update if needed, or keep as is to log in this folder.

Night mode is automatic (7 PM–6 AM) and can also be toggled in the UI.

---

### Running Ira
1) Ensure FFmpeg is available (see Requirements).
2) Install dependencies: `pip install edge-tts pydub Pillow opencv-python mediapipe`.
3) Verify/update paths in `main.py` (see Configuration).
4) Launch:
```bash
python "Ira_The Anti-Distraction Bot/main.py"
```

On first run, Ira pre‑generates audio for common phrases and plays a welcome message.

---

### Using the App
- Enter the number of hours to study and click “Start”. Ira auto‑selects a technique:
  - ≤ 3 hours → Pomodoro (25 min focus / 5 min break)
  - ≤ 6 hours → 52/17
  - > 6 hours → 90/20
- Check “Test Mode Only for developer” for a quick demo (seconds instead of minutes).
- Optionally enable “Enable Motion Sensor (Webcam)” to pause when you leave and resume when you’re detected again.
- Use “Toggle Night Mode” to switch voices/styling context.
- “Stop” will end the current session gracefully; Ira will acknowledge and log the result.

Progress bar color:
- Accent (blue): focus
- Red: break (progress doesn’t advance during break)

---

### Motion Sensor Notes
- Uses MediaPipe Pose/Face Detection via your default webcam.
- If the webcam can’t be opened, Ira prints an error and continues without waiting indefinitely.
- While away, Ira periodically reminds: “Please return to your seat and focus!”.

Privacy: Frames are processed in memory for presence detection only; nothing is saved.

---

### Audio System
- Edge TTS synthesizes speech using the voice:
  - Day: `en-US-AnaNeural`
  - Night: `en-US-AnaNeural` (current config; you can change to any supported voice)
- Common phrases are cached as MP3 in `audio_cache/` for instant replay.
- pydub plays MP3 via FFmpeg.

If you change voices/phrases, Ira will (re)generate missing audio files at startup.

---

### Output Report
After a session completes, Ira appends a report to `study_report.txt`:
- Date, start/end times, duration
- Technique used
- Counts of breaks, distraction reminders, and hydration reminders

---

### Troubleshooting
- “FFmpeg not found” or no audio: Install FFmpeg and ensure it’s on PATH; restart shell.
- No voice playback the first time: Wait for pre‑generation to finish (cached next run).
- Webcam errors: Close other apps using the camera; ensure permissions are granted.
- Missing font error for day label: The app falls back to `arial.ttf` if the custom font can’t load.

---

### Customization Tips
- Change reminder intervals or phrases in `COMMON_PHRASES` and related timers in `run_session()`.
- Switch voices by updating `VOICE_DAY`/`VOICE_NIGHT` in `main.py`.
- Adjust colors/typography in `launch_gui()`.

---

### License
This project is provided as‑is for personal/educational use. Review third‑party licenses for Edge TTS, MediaPipe, OpenCV, Pillow, and FFmpeg before redistribution.


