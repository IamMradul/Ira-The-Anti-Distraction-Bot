import asyncio
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk
from datetime import datetime, timedelta
import edge_tts
from pydub import AudioSegment
from pydub.playback import play as play_audio
import threading
from queue import Queue
from PIL import Image, ImageTk, ImageDraw, ImageFont
import os
import cv2
import numpy as np
import mediapipe as mp
from tkinter import font as tkfont

# ---------------- Voice Settings ----------------
VOICE_DAY = "en-US-AnaNeural"
VOICE_NIGHT = "en-US-AnaNeural"
AUDIO_CACHE_DIR = "D:\\Project\\Ira_The Anti-Distraction Bot\\audio_cache"
night_mode_enabled = False
stop_requested = False  # Flag to stop the session manually
motion_sensor_enabled = False  # New global flag for motion sensor

# ---------------- Common Phrases ----------------
COMMON_PHRASES = [
    "Focus session started. Let's go!",
    "Time for a break. You earned it!",
    "Session complete! You did great!",
    "Please don't be distracted.",
    "Don't forget to drink water.",
    "Hydration check! Drink some water!",
    "Dear you stopped Session too early, Don't you want to study with me ha!",
    "Session stopped early. Take care!",
    "Welcome back! I'm Ira, your study companion. Ready to focus and do your best?",
    "Please return to your seat and focus!"
]

# ---------------- Audio Queue and Worker ----------------
audio_queue = Queue()

def audio_worker():
    while True:
        item = audio_queue.get()
        if item is None:
            break  # Allows for clean shutdown if needed
        text, force_night = item
        should_cache = text in COMMON_PHRASES
        audio_path = get_audio_path(text, force_night) if should_cache else None
        if should_cache and os.path.exists(audio_path):
            audio = AudioSegment.from_mp3(audio_path)
            play_audio(audio)
        else:
            # Generate and play (cache if static, temp if dynamic)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            voice = VOICE_NIGHT if night_mode_enabled or force_night else VOICE_DAY
            communicate = edge_tts.Communicate(text=text, voice=voice)
            if should_cache:
                loop.run_until_complete(communicate.save(audio_path))
                loop.close()
                audio = AudioSegment.from_mp3(audio_path)
                play_audio(audio)
            else:
                temp_path = "temp_dynamic_message.mp3"
                loop.run_until_complete(communicate.save(temp_path))
                loop.close()
                audio = AudioSegment.from_mp3(temp_path)
                play_audio(audio)
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
        audio_queue.task_done()

audio_thread = threading.Thread(target=audio_worker, daemon=True)
audio_thread.start()

# ---------------- Audio Cache Utilities ----------------
def get_audio_path(text, force_night=False):
    voice = VOICE_NIGHT if night_mode_enabled or force_night else VOICE_DAY
    safe_text = text.replace(" ", "_").replace("'", "").replace("!", "").replace(",", "").replace("?", "")[:40]
    filename = f"{voice}_{safe_text}.mp3"
    return os.path.join(AUDIO_CACHE_DIR, filename)

def pre_generate_audio():
    os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    tasks = []
    for phrase in COMMON_PHRASES:
        for force_night in [False, True]:
            audio_path = get_audio_path(phrase, force_night)
            if not os.path.exists(audio_path):
                tasks.append(generate_and_save_audio(phrase, force_night, audio_path))
    if tasks:
        loop.run_until_complete(asyncio.gather(*tasks))
    loop.close()

async def generate_and_save_audio(text, force_night, audio_path):
    voice = VOICE_NIGHT if night_mode_enabled or force_night else VOICE_DAY
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(audio_path)

# ---------------- Speak Function ----------------
def speak(text, force_night=False):
    audio_queue.put((text, force_night))

# ---------------- Motion Sensor (Webcam) ----------------
def is_user_present_mediapipe(timeout=10):
    cap = cv2.VideoCapture(0)
    mp_pose = mp.solutions.pose
    mp_face = mp.solutions.face_detection
    pose = mp_pose.Pose()
    face = mp_face.FaceDetection(model_selection=0, min_detection_confidence=0.5)
    present = False
    start_time = datetime.now()
    while (datetime.now() - start_time).total_seconds() < timeout:
        ret, frame = cap.read()
        if not ret:
            continue
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        pose_results = pose.process(rgb)
        face_results = face.process(rgb)
        if pose_results.pose_landmarks or (face_results.detections and len(face_results.detections) > 0):
            present = True
            break
        cv2.waitKey(1)
    cap.release()
    cv2.destroyAllWindows()
    return present

# ---------------- Efficient Motion Sensor (Webcam) ----------------
def wait_until_user_returns(timeout=1, consecutive_required=3):
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print('Error: Webcam could not be opened.')
        return True  # Treat as stopped to avoid infinite loop
    mp_pose = mp.solutions.pose
    mp_face = mp.solutions.face_detection
    pose = mp_pose.Pose()
    face = mp_face.FaceDetection(model_selection=0, min_detection_confidence=0.5)
    consecutive_present = 0
    stop = False
    reminder_interval = 5
    last_reminder = datetime.now() - timedelta(seconds=reminder_interval)
    try:
        while not stop:
            ret, frame = cap.read()
            if not ret:
                continue
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pose_results = pose.process(rgb)
            face_results = face.process(rgb)
            present = pose_results.pose_landmarks or (face_results.detections and len(face_results.detections) > 0)
            if present:
                consecutive_present += 1
            else:
                consecutive_present = 0
            now_time = datetime.now()
            if (now_time - last_reminder).total_seconds() >= reminder_interval and consecutive_present < consecutive_required:
                speak("Please return to your seat and focus!")
                last_reminder = now_time
            if consecutive_present >= consecutive_required:
                break
            for _ in range(timeout):
                if stop_requested:
                    stop = True
                    break
                cv2.waitKey(1)
                asyncio.sleep(0)
            if stop:
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
    return stop

# ---------------- Study Plan ----------------
def get_study_plan(hours, test_mode=False):
    if test_mode:
        return "Test Mode", 0.5, 0.2  # 30 sec focus, 12 sec break
    if hours <= 3:
        return "Pomodoro", 25, 5
    elif hours <= 6:
        return "52-17", 52, 17
    else:
        return "90-20", 90, 20

# ---------------- Report Writer ----------------
def write_report(start_time, end_time, technique, breaks, distractions, waters):
    duration = end_time - start_time
    with open("D:\\Project\\Ira_The Anti-Distraction Bot\\study_report.txt", "a", encoding="utf-8") as f:
        f.write(f"\n📚 Study Report - {start_time.date()}\n")
        f.write(f"Start Time: {start_time.strftime('%H:%M:%S')}\n")
        f.write(f"End Time: {end_time.strftime('%H:%M:%S')}\n")
        f.write(f"Duration: {duration}\n")
        f.write(f"Technique: {technique}\n")
        f.write(f"Breaks: {breaks}\nDistractions: {distractions}\nWaters: {waters}\n")
        f.write("-" * 40 + "\n")

# ---------------- Study Loop ----------------
def run_session(hours, update_status, test_mode=False, motion_sensor=False, root=None, update_progress=None):
    global stop_requested
    stop_requested = False
    technique, work_min, break_min = get_study_plan(hours, test_mode)
    start_time = datetime.now()
    end_time = start_time + timedelta(minutes=hours*60 if not test_mode else 2)

    next_distraction = start_time + timedelta(minutes=15 if not test_mode else 0.3)
    next_water = start_time + timedelta(minutes=30 if not test_mode else 0.6)

    breaks = distractions = waters = 0
    now = datetime.now
    total_seconds = (end_time - start_time).total_seconds()

    async def bot_loop():
        nonlocal next_distraction, next_water, breaks, distractions, waters
        while now() < end_time:
            if stop_requested:
                update_status("🛑 Stopped.")
                speak("Dear you stopped Session too early, Don't you want to study with me ha!")
                return

            update_status("🔵 Focus time...")
            speak("Focus session started. Let's go!")
            work_end = now() + timedelta(minutes=work_min)
            focus_time_left = (work_end - now()).total_seconds()
            while focus_time_left > 0:
                if stop_requested:
                    update_status("🛑 Stopped.")
                    speak("Dear you stopped Session too early, Don't you want to study with me ha!")
                    return
                if now() >= next_distraction:
                    speak("Please don't be distracted.")
                    distractions += 1
                    next_distraction = now() + timedelta(minutes=15 if not test_mode else 0.3)
                if now() >= next_water:
                    speak("Don't forget to drink water.")
                    waters += 1
                    next_water = now() + timedelta(minutes=30 if not test_mode else 0.6)
                # Motion sensor check with body detection and pause logic
                if motion_sensor:
                    present = await asyncio.get_event_loop().run_in_executor(None, is_user_present_mediapipe, 5)
                    if not present:
                        update_status("⏸ Paused: Not detected on seat.")
                        # Efficiently wait until user returns, using webcam only once
                        loop = asyncio.get_event_loop()
                        stopped = await loop.run_in_executor(None, wait_until_user_returns, 1, 3)
                        if stop_requested or stopped:
                            update_status("🛑 Stopped.")
                            speak("Dear you stopped Session too early, Don't you want to study with me ha!")
                            return
                        update_status("🔵 Focus time resumed!")
                        speak("Welcome back! Let's continue focusing.")
                        # Recalculate work_end to not lose time
                        work_end = now() + timedelta(seconds=focus_time_left)
                        next_distraction = now() + timedelta(minutes=15 if not test_mode else 0.3)
                        next_water = now() + timedelta(minutes=30 if not test_mode else 0.6)
                await asyncio.sleep(0.2)
                focus_time_left = (work_end - now()).total_seconds()
                # Update progress bar (green, running)
                if update_progress:
                    elapsed = (now() - start_time).total_seconds()
                    percent = min(100, int((elapsed / total_seconds) * 100))
                    update_progress(percent, break_time=False)

            update_status("🟡 Break time...")
            # Announce break duration
            if break_min < 1:
                speak(f"You have received a break of {int(break_min*60)} seconds. Please return to your seat on time!")
            else:
                speak(f"You have received a break of {int(break_min)} minutes. Please return to your seat on time!")
            speak("Time for a break. You earned it!")
            breaks += 1
            break_end = now() + timedelta(minutes=break_min)

            # During break, progress bar turns red and stops
            if update_progress:
                elapsed = (now() - start_time).total_seconds()
                percent = min(100, int((elapsed / total_seconds) * 100))
                update_progress(percent, break_time=True)

            while now() < break_end:
                if stop_requested:
                    update_status("🛑 Stopped.")
                    speak("Session stopped early. Take care!")
                    return
                if now() >= next_water:
                    speak("Hydration check! Drink some water!")
                    waters += 1
                    next_water = now() + timedelta(minutes=30 if not test_mode else 0.6)
                await asyncio.sleep(0.2)
                # Progress bar stays red and does not advance
                if update_progress:
                    # Do not advance percent during break
                    update_progress(percent, break_time=True)

        update_status("✅ Session Complete!")
        speak("Session complete! You did great!")
        write_report(start_time, datetime.now(), technique, breaks, distractions, waters)
        if update_progress:
            update_progress(100, break_time=False)
        messagebox.showinfo("Ira", "✅ Study session complete!")
        # Automatically close the program after session complete
        if root is not None:
            root.quit()
            root.destroy()
        os._exit(0)

    asyncio.run(bot_loop())

# ---------------- GUI ----------------
def launch_gui():
    def start_session():
        try:
            hrs = float(entry.get())
            if hrs <= 0:
                raise ValueError
            status_label.config(text="Starting...")
            threading.Thread(target=run_session, args=(hrs, lambda msg: status_label.config(text=msg), test_mode_var.get(), motion_sensor_var.get(), root, update_progress), daemon=True).start()
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter a valid number of hours.")

    def stop_session():
        global stop_requested
        stop_requested = True
        messagebox.showinfo("Ira", "🛑 Session will be stopped soon.")

    def toggle_night_mode():
        global night_mode_enabled
        night_mode_enabled = not night_mode_enabled
        mode = "ON" if night_mode_enabled else "OFF"
        mode_label.config(text=f"Night Mode: {mode}")
        messagebox.showinfo("Night Mode", f"Night Mode is now {mode}.")

    def update_progress(percent, break_time=False):
        root.after(0, lambda: draw_color_bar(percent, break_time))

    # Auto Night Mode: enabled after 7 PM to 6 AM
    global night_mode_enabled
    current_hour = datetime.now().hour
    night_mode_enabled = current_hour >= 19 or current_hour < 6

    # 60-30-10 Color Rule
    DOMINANT_COLOR = "#181A1B"  # 60% (background)
    SECONDARY_COLOR = "#282C34" # 30% (panels, entries, buttons)
    ACCENT_COLOR = "#4FC3F7"    # 10% (progress bar, highlights, button hover)
    FG_COLOR = "#fff"
    FG_SUBTLE = "#bfc7d5"

    # Use a modern, consistent font
    MAIN_FONT = ("Segoe UI", 11)
    TITLE_FONT = ("Segoe UI", 18, "bold")
    CLOCK_DATE_FONT = ("Segoe UI", 13, "bold")
    CLOCK_TIME_FONT = ("Segoe UI", 16, "bold")

    root = tk.Tk()
    root.title("Ira - Study Bot")
    root.geometry("450x700")
    root.config(bg=DOMINANT_COLOR, highlightthickness=2, highlightbackground=SECONDARY_COLOR)

    # Render the day as an image using Pillow and custom font
    def render_day_image(day_str):
        font_path = os.path.join("dark_monday", "Dark monday black.ttf")
        font_size = 54
        img_w, img_h = 340, 70
        img = Image.new("RGBA", (img_w, img_h), (24, 26, 27, 0))  # match DOMINANT_COLOR
        try:
            font = ImageFont.truetype(font_path, font_size)
        except Exception as e:
            print("Could not load custom font for day label:", e)
            font = ImageFont.truetype("arial.ttf", font_size)
        draw = ImageDraw.Draw(img)
        bbox = draw.textbbox((0, 0), day_str, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((img_w-w)//2, (img_h-h)//2), day_str, font=font, fill=(255,255,255,255))
        return ImageTk.PhotoImage(img)

    # Placeholder for the image label
    day_img_label = tk.Label(root, bg=DOMINANT_COLOR, borderwidth=0, highlightthickness=0)
    day_img_label.pack(pady=(5, 0))

    # Stylish Clock (NEW)
    date_label = tk.Label(root, text="", font=CLOCK_DATE_FONT, bg=DOMINANT_COLOR, fg=FG_SUBTLE)
    date_label.pack(pady=(0, 2))
    time_label = tk.Label(root, text="", font=CLOCK_TIME_FONT, bg=DOMINANT_COLOR, fg=FG_COLOR)
    time_label.pack(pady=(0, 5))

    # Separator line
    sep = tk.Frame(root, bg=SECONDARY_COLOR, height=2, width=500)
    sep.pack(pady=(0, 5))

    def update_clock():
        now = datetime.now()
        day_str = now.strftime("%A").upper()
        date_str = now.strftime("%d  %B, %Y.")
        time_str = now.strftime("- %I:%M %p -").lstrip('0').replace(' 0', ' ')
        # Render and update the day image
        day_img = render_day_image(day_str)
        day_img_label.configure(image=day_img)
        day_img_label.image = day_img
        date_label.config(text=date_str)
        time_label.config(text=time_str)
        root.after(1000, update_clock)
    update_clock()

    # Anime Character Image (larger)
    img_path = "D:\\Project\\Ira_The Anti-Distraction Bot\\Ira Sensei.jpg"
    if os.path.exists(img_path):
        img = Image.open(img_path).resize((200, 200))
        tk_img = ImageTk.PhotoImage(img)
        img_label = tk.Label(root, image=tk_img, bg=DOMINANT_COLOR)
        img_label.image = tk_img
        img_label.pack(pady=(0, 5))

    # Title
    tk.Label(root, text="Ira Sensei", font=TITLE_FONT, bg=DOMINANT_COLOR, fg=FG_COLOR).pack(pady=5)

    # Input row: label and entry side by side
    input_frame = tk.Frame(root, bg=DOMINANT_COLOR)
    input_frame.pack(pady=(5, 5))
    tk.Label(input_frame, text="Hours to Study:", font=MAIN_FONT, bg=DOMINANT_COLOR, fg=FG_COLOR).pack(side=tk.LEFT, padx=(0, 8))
    entry = tk.Entry(input_frame, font=MAIN_FONT, width=10, bg=SECONDARY_COLOR, fg=FG_COLOR, insertbackground=FG_COLOR, relief="flat", highlightthickness=1, highlightbackground=FG_SUBTLE, bd=0)
    entry.pack(side=tk.LEFT)

    # Test Mode Checkbox
    test_mode_var = tk.BooleanVar()
    tk.Checkbutton(root, text="Test Mode Only for developer", variable=test_mode_var, bg=DOMINANT_COLOR, fg=FG_SUBTLE, font=MAIN_FONT, selectcolor=SECONDARY_COLOR, activebackground=DOMINANT_COLOR, activeforeground=FG_COLOR, bd=0, highlightthickness=0).pack(pady=(0, 2))

    # Motion Sensor Checkbox
    motion_sensor_var = tk.BooleanVar()
    tk.Checkbutton(root, text="Enable Motion Sensor (Webcam)", variable=motion_sensor_var, bg=DOMINANT_COLOR, fg=FG_SUBTLE, font=MAIN_FONT, selectcolor=SECONDARY_COLOR, activebackground=DOMINANT_COLOR, activeforeground=FG_COLOR, bd=0, highlightthickness=0).pack(pady=(0, 10))

    # Start & Stop Buttons (same row, more space)
    btn_frame = tk.Frame(root, bg=DOMINANT_COLOR)
    btn_frame.pack(pady=5)
    def on_enter(e): e.widget.config(bg=ACCENT_COLOR, fg=DOMINANT_COLOR)
    def on_leave(e): e.widget.config(bg=SECONDARY_COLOR, fg=FG_COLOR)
    start_btn = tk.Button(btn_frame, text="Start", command=start_session, font=MAIN_FONT, bg=SECONDARY_COLOR, fg=FG_COLOR, width=12, relief="flat", bd=0, activebackground=ACCENT_COLOR, activeforeground=DOMINANT_COLOR, highlightthickness=1, highlightbackground=FG_SUBTLE)
    start_btn.pack(side=tk.LEFT, padx=20)
    start_btn.bind("<Enter>", on_enter)
    start_btn.bind("<Leave>", on_leave)
    stop_btn = tk.Button(btn_frame, text="Stop", command=stop_session, font=MAIN_FONT, bg=SECONDARY_COLOR, fg=FG_COLOR, width=12, relief="flat", bd=0, activebackground=ACCENT_COLOR, activeforeground=DOMINANT_COLOR, highlightthickness=1, highlightbackground=FG_SUBTLE)
    stop_btn.pack(side=tk.LEFT, padx=20)
    stop_btn.bind("<Enter>", on_enter)
    stop_btn.bind("<Leave>", on_leave)

    # Night Mode Toggle
    night_btn = tk.Button(root, text="Toggle Night Mode", command=toggle_night_mode, font=MAIN_FONT, bg=SECONDARY_COLOR, fg=FG_COLOR, relief="flat", bd=0, activebackground=ACCENT_COLOR, activeforeground=DOMINANT_COLOR, highlightthickness=1, highlightbackground=FG_SUBTLE)
    night_btn.pack(pady=(5, 0))
    night_btn.bind("<Enter>", on_enter)
    night_btn.bind("<Leave>", on_leave)

    # Night Mode Status
    mode_label = tk.Label(root, text=f"Night Mode: {'ON' if night_mode_enabled else 'OFF'}", font=("Segoe UI", 9), bg=DOMINANT_COLOR, fg=FG_SUBTLE)
    mode_label.pack(pady=2)

    # Status Label
    status_label = tk.Label(root, text="Idle", font=("Segoe UI", 10), bg=DOMINANT_COLOR, fg=FG_COLOR)
    status_label.pack(pady=5)

    # Custom Color Progress Bar (Canvas)
    color_canvas = tk.Canvas(root, width=300, height=24, bg=SECONDARY_COLOR, highlightthickness=0, bd=0)
    color_canvas.pack(pady=5)

    def draw_color_bar(percent, is_break):
        color_canvas.delete("all")
        color = ACCENT_COLOR if not is_break else "#ff4444"  # Accent for focus, red for break
        bar_length = int(5.0 * percent)
        # Rounded corners for the progress bar
        r = 10
        if bar_length > 0:
            color_canvas.create_rectangle(2, 4, bar_length, 20, fill=color, outline="#888", width=1)
            color_canvas.create_oval(2, 4, 2+r, 4+r, fill=color, outline=color)
            color_canvas.create_oval(bar_length-r, 20-r, bar_length, 20, fill=color, outline=color)
        color_canvas.create_rectangle(2, 4, 500-2, 20, outline="#888", width=1)
        color_canvas.create_text(250, 12, text=f"{percent}%", fill=FG_COLOR, font=("Segoe UI", 10, "bold"))

    # Store break state
    is_break_time = [False]

    def update_progress(percent, break_time=False):
        is_break_time[0] = break_time
        root.after(0, lambda: draw_color_bar(percent, break_time))

    root.mainloop()

# ------------ Run Welcome & Launch GUI -------------
def play_welcome_message():
    speak("Welcome back! I'm Ira, your study companion. Ready to focus and do your best?")

# Pre-generate audio cache at startup
pre_generate_audio()

threading.Thread(target=play_welcome_message, daemon=True).start()

# -------------- Launch GUI --------------
launch_gui()

