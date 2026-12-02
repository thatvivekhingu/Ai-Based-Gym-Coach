# 🏋️‍♂️ Vision-Based Workout System (AI Real-Time Gym Coach)

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.54.0-FF4B4B.svg?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-Pose%20Estimation-00C7B7.svg?logo=google&logoColor=white)](https://developers.google.com/mediapipe)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8.svg?logo=opencv&logoColor=white)](https://opencv.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An intelligent, real-time computer vision fitness trainer that monitors exercise form, tracks repetitions, calculates joint biomechanics, and delivers audio & visual feedback directly through an interactive WebRTC Streamlit interface.

---

<a id="toc"></a>

## 📑 Table of Contents

- [💻 Tech Stack](#tech-stack)
- [🏋️ Supported Exercises & Tracked Metrics](#exercises)
- [🎥 Video Feature – Complete Workflow](#video-workflow)
- [🎙️ Voice Feedback Feature – Complete Workflow](#voice-workflow)
  - [Implementation View – Class Map](#voice-class-map)
- [📂 Project Structure](#project-structure)
- [🧩 Module & Class Reference](#module-reference)
- [✨ Features Breakdown](#features)
- [💡 Why This Project Matters](#why)
- [🚀 Getting Started](#getting-started)
- [🗺️ Roadmap & Project Status](#roadmap)
- [🤝 Contributing](#contributing)
- [📄 License](#license)

---

<a id="tech-stack"></a>

## 💻 Tech Stack

| Layer | Technology | Role in the system |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Core application language |
| **UI** | Streamlit `1.54.0` | Dashboard, sidebar controls, workout history |
| **Camera streaming** | `streamlit-webrtc` `0.64.5` | Low-latency browser webcam capture |
| **Pose detection** | MediaPipe Tasks `0.10.14` | 33-point 3D body landmark extraction |
| **Image processing** | OpenCV (headless) `4.10.0` | Frame transforms, skeleton & overlay drawing |
| **Database** | SQLite (stdlib `sqlite3`) | User accounts and workout history |
| **Voice synthesis** | gTTS `2.5.3` | Converts coaching text to spoken audio |
| **Coaching intelligence** | Groq LLM API | Generates short, situational coaching cues |
| **Data handling** | pandas `2.2.3` | Aggregates workout history for display |

---

<a id="exercises"></a>

## 🏋️ Supported Exercises & Tracked Metrics

| Exercise | Tracked Biometrics | Form Quality Checks |
| :--- | :--- | :--- |
| **Squats** | Knee Angle, Back Angle | Depth Status (Parallel / Full / Shallow) |
| **Push-ups** | Elbow Angle, Body Alignment | Hip Sagging / Elevation Status |
| **Bicep Curls** | Elbow Angle | Shoulder Stability & Body Swing Detection |
| **Shoulder Press** | Elbow Angle, Arm Extension | Back Arching & Lockout Validation |
| **Lunges** | Front Knee Angle, Torso Angle | Balance & Knee Over Extension |

Every detector inherits from `BaseExercise` and reports reps through the same state machine: a joint angle crossing a **down** threshold arms the rep, and crossing the **up** threshold completes it. Landmarks below a `0.7` visibility score are ignored, so partially occluded or off-frame limbs never inflate the rep count.

| Exercise | Driving Joint | Down → Up Thresholds |
| :--- | :--- | :--- |
| Squats | Knee | `< 100°` → `≥ 160°` |
| Push-ups | Elbow | `< 90°` → `> 160°` |
| Bicep Curls | Elbow | `< 50°` (up) → `> 160°` (down) |
| Shoulder Press | Elbow | `> 160°` (up) → `< 90°` (down) |
| Lunges | Front Knee | `< 100°` → `> 160°` |

Each detector also picks the **more visible side** of the body frame by frame, so you can train facing either direction without reconfiguring anything.

---

<a id="video-workflow"></a>

### 🎥 1. Video Feature – Complete Workflow

The diagram below illustrates the end-to-end real-time video processing pipeline: from live webcam streaming via Streamlit WebRTC through MediaPipe pose estimation, metric calculation, SQLite database persistence, and UI updates.

![Video Feature – Complete Workflow](static/workflow.jpg)

#### Workflow Breakdown:
1. **Video Ingestion Loop (`Streamlit WebRTC`)**:
   - The user's live webcam stream is captured in real time via `streamlit-webrtc` (`Video Input`).
   - Frames are continuously passed to the custom `Video Processor Class`.
2. **Pose Detection & Kinematics (`MediaPipe & OpenCV`)**:
   - The `Detector Class` passes RGB frames to the Google MediaPipe Pose model to extract 33 3D body landmarks.
   - Computes biomechanical joint angles (e.g., knee, elbow, torso, back arch) and evaluates exercise posture.
3. **Frame Output & Feedback Loop**:
   - Real-time skeletons, angles, and feedback overlays are drawn directly onto the video frame (`Frame Output`).
   - The annotated frame is pushed to `Frame Update` for smooth WebRTC display in the browser.
4. **Metrics Update & Database Operations (`SQLite`)**:
   - Analyzes motion states to count repetitions and validate sets completed.
   - Evaluates progress against user-configured workout goals.
   - Saves session statistics and history into the local SQLite database.
5. **Reflects to UI**:
   - Updates live dashboard metrics, scorecards, repetition counters, and posture status in the Streamlit frontend.

> **Note on threading:** `VideoProcessorClass` runs on the WebRTC worker thread while Streamlit re-runs the UI on the main thread. Metrics are handed between them through a `threading.Lock`-guarded snapshot, which is why the processor exposes `get_latest_metrics()` / `set_latest_metrics()` instead of shared mutable state.

---

<a id="voice-workflow"></a>

### 🎙️ 2. Voice Feedback Feature – Complete Workflow

The diagram below illustrates how workout metrics and posture evaluations trigger real-time AI audio coaching: from kinematic metric detection through LLM reasoning and text-to-speech synthesis.

![Voice Feedback Feature – Complete Workflow](static/voice-workflow.jpg)

#### Workflow Breakdown:
1. **Kinematic Trigger (`Frame Output` ➔ `Metrics`)**:
   - Landmark detections from the video pipeline evaluate joint angles, repetition transitions, and form issues (e.g., knee caving, shallow squat, excessive back arch).
2. **Context Aggregation (`Metrics Update / Goal Progress`)**:
   - The system tracks exercise milestones (e.g., "5 reps completed", "Set 2 finished") or detects repeated posture errors requiring guidance.
3. **Voice Processor Class**:
   - Debounces notifications to prevent audio spam and constructs concise situational context (exercise, set, reps, specific posture fault).
4. **AI Coaching Intelligence (`LLM Model - Groq`)**:
   - High-speed inference using Groq generates quick, motivational, and biomechanically accurate coaching prompts (e.g., *"Keep your chest proud and drive through your heels!"*).
5. **Audio Synthesis (`Text-to-Speech - gTTS`)**:
   - Converts the AI coaching text into speech audio streams on the fly.
6. **Voice Feedback Output**:
   - Delivers hands-free auditory feedback directly to the lifter in real time, keeping workouts seamless and safe.

<a id="voice-class-map"></a>

#### 🧱 Implementation View – Class Map

The diagram above describes the pipeline conceptually. The sketch below is the implementation map: it shows which concrete class fulfils each stage, and how the voice pipeline is wired together inside `services/coaching/`.

![Voice Feedback Feature – Class Map](static/voice-pipeline-class-map.png)

**How the diagram maps to the code:**

| Diagram node | Code artefact | Responsibility |
| :--- | :--- | :--- |
| `Metrics update / Goal progress / DB Operations` | `sync_metrics_update()` in `services/tracking/metrics.py` | Reads the processor snapshot, derives sets/reps, writes to SQLite, and raises coaching events |
| `Frame output` | `VideoProcessorClass.recv()` in `services/vision/exercise_video_processor.py` | Produces the annotated frame and the metrics dict that feed the voice layer |
| `Voice Processor Class` | `VoicePipeline` in `services/coaching/voice_pipeline.py` | Entry point via `process_event(event, exercise, metrics)`; debounces repeat events and composes the LLM context |
| `LLM Model` → **CoachLLM Class** | `LLMCoach` in `services/coaching/llm.py` | Sends the system `PROMPT` plus event context to Groq and returns a one-line coaching cue |
| `Text to Speech` → **TextToSpeech Class** | `TextToSpeech` in `services/coaching/tts.py` | Synthesises the cue into an audio stream with gTTS |
| `Voice Pipeline Completion (connect llm & tts)` | `VoicePipeline` + `autoplay_audio()` | Chains `LLMCoach` → `TextToSpeech` and pushes the result to the browser for hands-free playback |

**Events that the pipeline reacts to** — defined in the system prompt in `services/config/workout_config.py` and raised from `main.py` and `services/tracking/metrics.py`:

| Event | Raised when | Coaching style |
| :--- | :--- | :--- |
| `workout_started` | User clicks **Start Workout** | A motivating, sharp command to begin |
| `set_completed` | `sets_completed` increments | Direct praise for finishing the set |
| `workout_completed` | Target sets reached, or **End Workout** clicked | A warm closing for the session |
| `no_pose_detected` | MediaPipe returns no landmarks | Instruction to reposition within the frame |
| `ongoing_form_check` | Every metrics sync while training | A precise correction, or brief encouragement if the form is clean |

---

<a id="project-structure"></a>

## 📂 Project Structure

```text
Vision-Based-Workout-System/
├── main.py                              # Streamlit entry point: sidebar, WebRTC mount, history table
├── requirements.txt
├── .env.example                         # Template for GROQ_API_KEY
│
├── core/
│   └── base_exercise.py                 # BaseExercise ABC: angle math, landmark access, rep/stage state
│
├── detectors/                           # One rule-based form analyser per exercise
│   ├── squat.py                         # SquatDetector
│   ├── pushup.py                        # PushUpDetector
│   ├── biceps_curl.py                   # BicepsCurlDetector
│   ├── shoulder_press.py                # ShoulderPressDetector
│   └── lunges.py                        # LungesDetector
│
├── services/
│   ├── auth/
│   │   └── login_wall.py                # Username gate + styled login screen
│   ├── coaching/                        # AI voice coaching layer
│   │   ├── llm.py                       # LLMCoach  -> Groq inference
│   │   ├── tts.py                       # TextToSpeech -> gTTS synthesis
│   │   └── voice_pipeline.py            # VoicePipeline -> event debounce + LLM/TTS chaining
│   ├── config/
│   │   └── workout_config.py            # EXERCISE_OPTIONS, POSE_CONNECTIONS, METRICS_FIELDS, PROMPT
│   ├── persistence/
│   │   └── exercise_repository.py       # SQLite schema + user/exercise queries
│   ├── state/
│   │   └── session_defaults.py          # st.session_state bootstrap values
│   ├── tracking/
│   │   └── metrics.py                   # sync_metrics_update(): reps -> sets -> DB -> voice events
│   ├── ui/
│   │   └── style_loader.py              # CSS, local font and WebRTC iframe style injection
│   └── vision/
│       └── exercise_video_processor.py  # VideoProcessorClass: the WebRTC frame loop
│
├── ml_models/
│   └── pose_landmarker_full.task        # MediaPipe pose landmarker model (~9 MB)
│
└── static/
    ├── style.css
    ├── AdobeClean.otf
    ├── workflow.jpg                     # Video pipeline diagram
    ├── voice-workflow.jpg               # Voice pipeline diagram (conceptual)
    ├── voice-pipeline-class-map.png     # Voice pipeline diagram (class map)
    └── architecture-flow.png            # Video pipeline class map
```

---

<a id="module-reference"></a>

## 🧩 Module & Class Reference

### Vision & Detection

| File | Class / Function | Responsibility |
| :--- | :--- | :--- |
| `core/base_exercise.py` | `BaseExercise` (ABC) | Shared contract for all detectors: `calculate_angle()` (3-point angle via dot product), `get_point()`, `reps`/`stage` state, abstract `process()` and `reset()` |
| `detectors/squat.py` | `SquatDetector` | Knee and back angle, depth status |
| `detectors/pushup.py` | `PushUpDetector` | Elbow angle, body alignment, hip sag vs. pike detection |
| `detectors/biceps_curl.py` | `BicepsCurlDetector` | Elbow angle, elbow drift from shoulder, torso swing via `atan2` |
| `detectors/shoulder_press.py` | `ShoulderPressDetector` | Elbow angle, lockout extension stage, back arch severity |
| `detectors/lunges.py` | `LungesDetector` | Front knee angle, torso angle, lateral balance offset |
| `services/vision/exercise_video_processor.py` | `VideoProcessorClass` | WebRTC `recv()` loop, MediaPipe `PoseLandmarker` in `VIDEO` mode, skeleton and overlay drawing, thread-safe metrics exchange, per-exercise detector routing |

### Tracking & Persistence

| File | Class / Function | Responsibility |
| :--- | :--- | :--- |
| `services/tracking/metrics.py` | `sync_metrics_update(context)` | Pulls the latest metrics snapshot into `session_state`, derives sets/reps completion, persists finished sets, and fires coaching events |
| `services/persistence/exercise_repository.py` | `init_db()`, `get_user()`, `create_user()`, `get_or_create_user()`, `add_exercise()`, `get_users_exercises()` | SQLite schema creation and all read/write access; connection is cached with `@st.cache_resource` |

### Coaching

| File | Class / Function | Responsibility |
| :--- | :--- | :--- |
| `services/coaching/llm.py` | `LLMCoach` | Wraps the Groq client; turns an event + form issue into a short spoken cue |
| `services/coaching/tts.py` | `TextToSpeech` | gTTS synthesis of the cue into playable audio |
| `services/coaching/voice_pipeline.py` | `VoicePipeline`, `autoplay_audio()` | Debounces events, orchestrates `LLMCoach` → `TextToSpeech`, and returns `(audio, text)` for browser autoplay |

### UI, Config & State

| File | Class / Function | Responsibility |
| :--- | :--- | :--- |
| `main.py` | `main()` | Page config, login gate, workout-plan sidebar, live metric readouts, WebRTC mount, aggregated history table |
| `services/auth/login_wall.py` | `render_login_wall()` | Returns `True` once a username is set; renders the branded login form otherwise |
| `services/state/session_defaults.py` | `initial_session_defaults()` | Seeds every `session_state` key the UI reads, so no widget renders against a missing value |
| `services/config/workout_config.py` | `EXERCISE_OPTIONS`, `POSE_CONNECTIONS`, `METRICS_FIELDS`, `PROMPT` | Single source of truth for exercise names, skeleton edges, per-exercise metric fields and the coaching system prompt |
| `services/ui/style_loader.py` | `load_css()`, `inject_local_font()`, `inject_webrtc_styles()` | Loads `style.css`, base64-embeds the local font, and patches styles into the WebRTC iframe |

---

<a id="features"></a>

## ✨ Features Breakdown

- **Real-time pose detection** — 33 3D landmarks per frame via MediaPipe Tasks, running in `VIDEO` mode for temporal tracking.
- **Five rule-based exercise detectors** — squats, push-ups, bicep curls, shoulder press and lunges, each with its own form checks.
- **Automatic rep and set counting** — angle-threshold state machine with visibility gating to reject bad frames.
- **Live form correction** — posture status drawn onto the video feed and mirrored in the sidebar metrics.
- **Side-agnostic tracking** — the detector follows whichever side of the body is more visible.
- **Workout planning** — choose exercise, target sets and reps per set before starting a session.
- **User login and history** — per-user sessions with workout history aggregated by exercise and date.
- **AI-generated coaching feedback** — concise, situational cues from a Groq-hosted LLM.
- **Voice output** — cues spoken aloud through gTTS so the lifter never has to look at the screen.

---

<a id="why"></a>

## 💡 Why This Project Matters

**The problem.** Bad form is the main cause of avoidable gym injuries, and it is also the hardest thing to self-correct — you cannot watch your own back angle mid-squat, and a mirror only helps from one direction. Personal training is the usual fix, but it is expensive and not available on every set of every session.

**The approach.** This project puts the correction loop where the lifter already is: in front of a camera, counting their own reps. It analyses posture frame by frame, counts only reps that actually met depth, and speaks the correction out loud while the set is still happening — which is the only moment the feedback can change anything.

**What it demonstrates technically.** The system is a complete real-time pipeline rather than a single model call:

- **Computer vision** — pose estimation and biomechanical angle computation from raw landmarks.
- **Rule-based AI** — deterministic, explainable form analysis and rep state machines, where a black-box classifier would be unsafe to trust.
- **Real-time processing** — sustaining a frame loop and a re-rendering UI concurrently, with thread-safe handoff between them.
- **LLM integration** — using a language model for the one job it is genuinely better at: phrasing a known fault as a useful, encouraging instruction.
- **Speech synthesis** — closing the loop hands-free, with debouncing so the coach does not talk over itself.
- **Persistence and state** — turning a live stream into durable, queryable training history.

---

<a id="getting-started"></a>

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.10+**
- A working **Webcam**
- A **Groq API key** ([free tier available](https://console.groq.com/keys)) for the voice coaching layer
- (Optional) [uv](https://github.com/astral-sh/uv) for fast package management

### 2. Clone the Repository
```bash
git clone https://github.com/thatvivekhingu/Vision-Based-Workout-System.git
cd Vision-Based-Workout-System
```

### 3. Create & Activate Virtual Environment

**Using `uv` (Recommended):**
```bash
# Create venv
uv venv

# Activate venv
# On Windows (PowerShell):
.venv\Scripts\activate
# On Linux / macOS:
source .venv/bin/activate
```

**Using standard `python -m venv`:**
```bash
python -m venv .venv
.venv\Scripts\activate   # Windows PowerShell
```

### 4. Install Dependencies
```bash
# Using uv
uv pip install -r requirements.txt

# Or using standard pip
pip install -r requirements.txt
```

### 5. Setup Environment Variables
Copy the template and fill in your key:
```bash
cp .env.example .env     # On Windows PowerShell: copy .env.example .env
```
```env
GROQ_API_KEY=your_groq_api_key_here
```

### 6. Run the Application
```bash
streamlit run main.py
```
Open your browser and navigate to `http://localhost:8501`, allow camera access when prompted, then set your workout plan in the sidebar and click **Start Workout**.

### 7. First-Run Notes
- The pose model ships with the repository at `ml_models/pose_landmarker_full.task` — no separate download step is required.
- A `data.db` SQLite file is created in the project root on first launch.
- WebRTC needs camera permission. If the video pane stays blank, check that no other application is holding the webcam.

---

<a id="roadmap"></a>

## 🗺️ Roadmap & Project Status

### ✅ Working
- MediaPipe pose detection through the Streamlit WebRTC frame loop
- All five exercise detectors with form checks and rep/set state machines
- Live metric overlays on the video feed and in the sidebar
- Workout planning (exercise / sets / reps) and progress readouts
- SQLite persistence with per-user workout history, aggregated by exercise and date
- Username login gate, custom CSS, local font and WebRTC iframe styling

### 🚧 In Progress — Voice Coaching Layer
`services/coaching/llm.py`, `tts.py` and `voice_pipeline.py` exist but are still empty placeholders, while `main.py` and `services/tracking/metrics.py` already import and call `LLMCoach`, `TextToSpeech`, `VoicePipeline` and `autoplay_audio`.

**Until these three modules are implemented, the application will fail at import time.** Remaining work:

- [ ] `LLMCoach` — Groq chat completion using the `PROMPT` system message from `workout_config.py`
- [ ] `TextToSpeech` — gTTS synthesis returning base64 audio for inline playback
- [ ] `VoicePipeline.process_event()` — event debouncing, form-issue extraction from the metrics dict, LLM → TTS chaining
- [ ] `autoplay_audio()` — inject an autoplaying `<audio>` element into the Streamlit page

### 🔭 Planned
- [ ] Per-rep tempo and range-of-motion scoring, not just a rep count
- [ ] Session summary screen with form-fault breakdown
- [ ] Charts over workout history instead of a flat table
- [ ] Additional exercises (deadlift, plank hold, lateral raise)
- [ ] Configurable detector thresholds per user, rather than fixed class constants
- [ ] Add a `LICENSE` file to match the MIT badge

---

<a id="contributing"></a>

## 🤝 Contributing

Contributions are welcome! Please follow these steps:
1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

<a id="license"></a>

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.
