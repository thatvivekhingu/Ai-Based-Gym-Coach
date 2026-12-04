<div align="center">

# 🏋️ AI Based Gym Coach

**Real-time computer vision workout tracking across 10 exercises, form correction, and proactive AI voice coaching.**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Live_Demo-Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://ai-based-gym-coach-v1.streamlit.app/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-Pose_Landmarker-0097A7?style=flat-square)](https://developers.google.com/mediapipe)
[![Groq](https://img.shields.io/badge/Groq-Llama_3.3_70B-F55036?style=flat-square)](https://groq.com/)
[![Notebook](https://img.shields.io/badge/Notebook-Backend_Math_%26_Accuracy-F37626?style=flat-square&logo=jupyter&logoColor=white)](AI_Gym_Coach_Backend_Analysis.ipynb)
[![GitHub Stars](https://img.shields.io/github/stars/thatvivekhingu/Ai-Based-Gym-Coach?style=flat-square&color=f59e0b)](https://github.com/thatvivekhingu/Ai-Based-Gym-Coach)

</div>

---

## 📸 Screenshots

### 1. Landing Page & Goal Onboarding
![Landing Page](static/screenshots/landing.png)

### 2. Exercise Setup & Pose-Tracked Form Guides
![Exercise Setup](static/screenshots/workout-setup.png)

### 3. Live Workout Coach & Biomechanics
![Live Workout Coach](static/screenshots/live-coach.png)

---

## 🏋️ Supported Exercises (10 Total)

| # | Exercise | Primary Landmarks & Thresholds | Wrong-Form Checks |
| :---: | :--- | :--- | :--- |
| 1 | **Squats** | Hip–Knee–Ankle (`< 100°` → `>= 160°`) | `TOO HIGH` depth, forward back lean (`< 130°`) |
| 2 | **Push-ups** | Shoulder–Elbow–Wrist (`< 90°` → `> 160°`) | Body alignment (`<= 140°`), `SAGGING` / `PIKED UP` (`±0.08`) |
| 3 | **Biceps Curls (Dumbbell)** | Shoulder–Elbow–Wrist (`< 50°` → `> 160°`) | `ELBOW DRIFTING` (`> 0.06`), `SWINGING` (`> 15°`) |
| 4 | **Shoulder Press** | Shoulder–Elbow–Wrist (`> 160°` → `< 90°`) | `Slight Arch` (`< 160°`), `Excessive Arch` (`< 140°`) |
| 5 | **Lunges** | Front Hip–Knee–Ankle (`< 100°` → `> 160°`) | `OFF BALANCE` (`\|shoulder_mid_x - hip_mid_x\| > 0.10`) |
| 6 | **Jumping Jacks** | Hip–Shoulder–Wrist (`> 145°`) + Hip–Ankle spread (`>= 1.35x`) | `ARMS LOW`, `FEET NARROW` |
| 7 | **Pull-ups / Chin-ups** | Shoulder–Elbow–Wrist (`> 160°` hang → `< 60°` top) | `KIPPING` leg-swing (`\|hip_x - ankle_x\| > 0.08`) |
| 8 | **Tricep Dips** | Shoulder–Elbow–Wrist (`< 90°` → `> 160°`) | `EXCESSIVE LEAN` (`torso_angle < 125°`) |
| 9 | **Plank Hold** | Shoulder–Hip–Ankle (`> 160°`) + hold timer (`s`) | `Poor Form` alignment, `SAGGING` / `PIKED UP` (`±0.08`) |
| 10 | **Mountain Climbers** | Shoulder–Hip–Knee drive (`< 85°` → `> 135°`) | `SAGGING` / `PIKED UP` plank hips (`±0.09`) |

---

## 📊 Accuracy & Performance

| Metric | Value | Details |
| :--- | :--- | :--- |
| **Pose Model** | MediaPipe `PoseLandmarker` | `pose_landmarker_full.task` in `VIDEO` mode (**33 3D landmarks**) |
| **Confidence & Gating** | `0.70` threshold | `0.7` detection / presence / tracking confidence + `0.7` landmark visibility gate |
| **Target Latency / Form** | `~100ms` / `95%` | Real-time WebRTC frame processing with biomechanical angle validation |
| **Voice Coach Latency** | `5s` debounce | Groq `llama-3.3-70b-versatile` + `gTTS` inline audio coaching |

### Benchmark Pose Detection (180 Frames per Exercise Video)

| Exercise | Detection Rate | Pass `@ 0.70` | Pass `@ 0.75` | Avg Visibility | Avg Latency | Rep Thresholds | Wrong-Form Rules |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **Squats** | `98.9%` | `96.7%` | `72.8%` | `79.1%` | `61.3 ms` | Knee `< 100°` → `>= 160°` | `TOO HIGH` / back `< 130°` |
| **Push-ups** | `100.0%` | `100.0%` | `100.0%` | `89.2%` | `66.9 ms` | Elbow `< 90°` → `> 160°` | `Poor Form` (`<= 140°`), `SAGGING` / `PIKED UP` (`±0.08`) |
| **Biceps Curls** | `93.3%` | `93.3%` | `93.3%` | `82.9%` | `65.0 ms` | Elbow `< 50°` → `> 160°` | `ELBOW DRIFTING` (`> 0.06`), `SWINGING` (`> 15°`) |
| **Shoulder Press** | `61.1%` | `61.1%` | `61.1%` | `95.4%` | `71.0 ms` | Elbow `> 160°` → `< 90°` | `Slight Arch` (`< 160°`), `Excessive Arch` (`< 140°`) |
| **Lunges** | `100.0%` | `100.0%` | `100.0%` | `89.4%` | `58.8 ms` | Knee `< 100°` → `> 160°` | `OFF BALANCE` (`|dx| > 0.10`) |

> 📘 **Full Mathematics & Visual Detection Notebook:** Inspect all vector angle formulas, elbow-drift/wrong-form geometry, annotated photo detections, and benchmark charts in [AI_Gym_Coach_Backend_Analysis.ipynb](AI_Gym_Coach_Backend_Analysis.ipynb).

---

## 🔄 System Architecture & Workflows

### 🎥 1. Video Feature – Complete Workflow
Live webcam frames stream via `streamlit-webrtc` to `VideoProcessorClass`, where MediaPipe extracts 33 3D landmarks, detectors validate joint angles & reps, annotated frames render back to the browser, and SQLite (`data.db`) persists session metrics.

![Video Feature – Complete Workflow](static/workflow.jpg)

### 🎙️ 2. Voice Feedback Feature – Complete Workflow
Kinematic milestones and repeated posture faults trigger `VoicePipeline`, which debounces events (`5s` cooldown), generates concise cues via **Groq (`llama-3.3-70b-versatile`)**, and synthesizes hands-free audio via **`gTTS`**.

![Voice Feedback Feature – Complete Workflow](static/voice-workflow.jpg)

### 🧱 3. Voice Pipeline – Class Map
Maps each pipeline stage to its concrete implementation across `services/tracking/metrics.py`, `services/vision/exercise_video_processor.py`, and `services/coaching/` (`VoicePipeline`, `LLMCoach`, `TextToSpeech`).

![Voice Feedback Feature – Class Map](static/voice-pipeline-class-map.png)

---

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend & Streaming** | Streamlit, `streamlit-webrtc`, Custom HTML/CSS (`static/style.css`, `landing_page/`) |
| **Computer Vision** | MediaPipe `PoseLandmarker` (`ml_models/pose_landmarker_full.task`), OpenCV, NumPy |
| **AI Voice Coaching** | Groq API (`llama-3.3-70b-versatile`), `gTTS` |
| **Database** | SQLite (`data.db`) |

---

## 🚀 Quickstart

```bash
git clone https://github.com/thatvivekhingu/Ai-Based-Gym-Coach.git
cd Ai-Based-Gym-Coach

uv venv
.venv\Scripts\activate          # Windows PowerShell (Linux/macOS: source .venv/bin/activate)
uv pip install -r requirements.txt
```

Create `.env` from `.env.example` and add your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Run the app:

```bash
streamlit run main.py
```

Open `http://localhost:8501`, enter your username & fitness goal, allow webcam access, and start training.

---

<div align="center">

**Created by Vivek Hingu**

</div>
