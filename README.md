<div align="center">

# 🏋️ AI Based Gym Coach

**Real-time computer vision workout tracking, form correction, and proactive AI voice coaching.**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-Pose_Landmarker-0097A7?style=flat-square)](https://developers.google.com/mediapipe)
[![Groq](https://img.shields.io/badge/Groq-Llama_3.3_70B-F55036?style=flat-square)](https://groq.com/)
[![GitHub Stars](https://img.shields.io/github/stars/thatvivekhingu/Ai-Based-Gym-Coach?style=flat-square&color=f59e0b)](https://github.com/thatvivekhingu/Ai-Based-Gym-Coach)

</div>

---

## 📸 Screenshots

| Landing Page | Exercise Setup & Form Guides | Live Workout Coach |
| :---: | :---: | :---: |
| ![Landing Page](static/screenshots/landing.png) | ![Exercise Setup](static/screenshots/workout-setup.png) | ![Live Workout Coach](static/screenshots/live-coach.png) |

---

## 📊 Accuracy & Performance

| Metric | Value | Details |
| :--- | :--- | :--- |
| **Pose Model** | MediaPipe `PoseLandmarker` | `pose_landmarker_full.task` in `VIDEO` mode (**33 3D landmarks**) |
| **Confidence & Gating** | `0.70` threshold | `0.7` detection / presence / tracking confidence + `0.7` landmark visibility gate |
| **Target Latency / Form** | `~100ms` / `95%` | Real-time WebRTC frame processing with biomechanical angle validation |
| **Voice Coach Latency** | `5s` debounce | Groq `llama-3.3-70b-versatile` + `gTTS` inline audio coaching |

### Benchmark Pose Detection (Real Workout Videos)

| Exercise | Frames Detected | Detection Rate | Rep Angle Thresholds | Form Checks |
| :--- | :---: | :---: | :--- | :--- |
| **Squats** | `271 / 300` | `90.3%` | Knee `< 100°` → `>= 160°` | Depth & torso posture |
| **Push-ups** | `277 / 277` | `100%` | Elbow `< 90°` → `> 160°` | Hip sag & body alignment |
| **Biceps Curls** | `599 / 599` | `100%` | Elbow `< 50°` → `> 160°` | Full extension & elbow swing |
| **Shoulder Press** | `359 / 359` | `100%` | Elbow `> 160°` → `< 90°` | Lockout & symmetry |
| **Lunges** | `300 / 300` | `100%` | Knee `< 100°` → `> 160°` | Front knee depth & torso uprightness |

---

## ⚡ What We Built

- **Real-Time Pose & Rep Engine:** Tracks 33 body landmarks per WebRTC frame (`services/vision/exercise_video_processor.py`), computes joint angles in `detectors/`, and counts valid reps/sets with live skeleton overlays.
- **Proactive AI Voice Coach:** Debounced event pipeline (`services/coaching/voice_pipeline.py`) sends form faults & rep milestones to **Groq `llama-3.3-70b-versatile`** and plays synthesized **`gTTS`** audio feedback.
- **Dark Workout Studio UI:** Custom `#0a0a0a` + amber theme with inline user goal onboarding, pose-tracked exercise demo videos (`static/videos/`), collapsible form guides, live Set/Rep & Biomechanics cards, and a live GitHub Stars pill.
- **Workout Persistence:** SQLite database (`data.db` via `services/persistence/exercise_repository.py`) saves completed and partial-rep sessions per user, viewable in **View Workout History**.

---

## 🔄 Architecture

<details>
<summary><b>Video & Voice Pipeline Diagrams</b></summary>

| Video Processing Loop | Voice Coaching Pipeline |
| :---: | :---: |
| ![Video Workflow](static/workflow.jpg) | ![Voice Workflow](static/voice-workflow.jpg) |

</details>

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
