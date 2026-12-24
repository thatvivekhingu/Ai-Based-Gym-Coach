import base64
import datetime
import json
import os
import time
import urllib.request
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

from landing import show_landing, sync_google_user_to_session
from services.config.workout_config import EXERCISE_OPTIONS
from services.persistence.exercise_repository import (
    add_exercise,
    get_user_profile,
    get_users_exercises,
    init_db,
    upsert_user_profile,
)
from services.state.session_defaults import initial_session_defaults
from services.ui.style_loader import inject_local_font, load_css

st.set_page_config(
    page_icon="🏋️‍♀️",
    page_title="AI Based Gym Coach",
    initial_sidebar_state="collapsed",
    layout="wide",
)

EXERCISE_GUIDE = {
    "Squats": {
        "focus": "Quads, Glutes & Core",
        "camera": "Side or 45° angle showing full body from head to feet.",
        "video": "static/videos/squat-guide.mp4",
        "tips": [
            "Keep your chest up and back neutral",
            "Push knees out in line with toes",
            "Lower until thighs are parallel to the floor",
        ],
    },
    "Push-ups": {
        "focus": "Chest, Shoulders & Triceps",
        "camera": "Side view showing your full plank line from shoulders to ankles.",
        "video": "static/videos/pushup-guide.mp4",
        "tips": [
            "Maintain a straight line from head to heels",
            "Keep elbows at ~45° from your torso",
            "Avoid letting your hips sag or pike up",
        ],
    },
    "Biceps Curls (Dumbbell)": {
        "focus": "Biceps & Forearms",
        "camera": "Front or slight side angle with upper body clearly visible.",
        "video": "static/videos/bicep-curl-guide.mp4",
        "tips": [
            "Pin your elbows close to your ribs",
            "Avoid swinging your torso for momentum",
            "Control the lowering phase slowly",
        ],
    },
    "Shoulder Press": {
        "focus": "Deltoids & Triceps",
        "camera": "Front view showing waist to overhead full arm extension.",
        "video": "static/videos/shoulder-press-guide.mp4",
        "tips": [
            "Brace your core to avoid excessive lower-back arch",
            "Press straight overhead until arms lock out",
            "Lower dumbbells smoothly to shoulder level",
        ],
    },
    "Lunges": {
        "focus": "Quads, Hamstrings & Balance",
        "camera": "Side view capturing both legs and torso posture.",
        "video": "static/videos/lunge-guide.mp4",
        "tips": [
            "Keep your torso upright throughout the rep",
            "Step far enough so front knee stays over ankle",
            "Drive back up through your front heel",
        ],
    },
    "Jumping Jacks": {
        "focus": "Full-Body Cardio & Conditioning",
        "camera": "Front view showing full body from overhead hands to feet.",
        "video": "static/videos/jumping-jacks-guide.mp4",
        "tips": [
            "Raise both arms above 145° overhead at the top",
            "Jump feet wider than hip-width in sync with arms",
            "Land softly on the balls of your feet",
        ],
    },
    "Pull-ups / Chin-ups": {
        "focus": "Lats, Upper Back & Biceps",
        "camera": "Front or 45° angle showing bar grip, torso, and legs.",
        "video": "static/videos/pullups-guide.mp4",
        "tips": [
            "Start each rep from a full dead hang (>160° elbow)",
            "Pull smoothly until your chin clears the bar (<60°)",
            "Keep legs steady and avoid kipping or swinging",
        ],
    },
    "Tricep Dips": {
        "focus": "Triceps, Chest & Anterior Delts",
        "camera": "Side view showing shoulder, elbow, wrist, and torso.",
        "video": "static/videos/tricep-dips-guide.mp4",
        "tips": [
            "Lower until elbows reach ~90° without shrugging shoulders",
            "Keep your torso upright with minimal forward lean",
            "Press back up to a clean elbow lockout (>160°)",
        ],
    },
    "Plank Hold": {
        "focus": "Core Stability, Abs & Lower Back",
        "camera": "Side view showing your full body line from shoulders to ankles.",
        "video": "static/videos/plank-hold-guide.mp4",
        "tips": [
            "Maintain a straight line (>160°) from shoulders to ankles",
            "Brace your core so hips stay level (no sagging or piking)",
            "Hold steady — timer counts seconds while form stays aligned",
        ],
    },
    "Mountain Climbers": {
        "focus": "Core, Hip Flexors & Cardio",
        "camera": "Side view showing your full plank line and alternating knee drives.",
        "video": "static/videos/mountain-climbers-guide.mp4",
        "tips": [
            "Keep shoulders stacked over wrists in a flat plank",
            "Drive each knee cleanly toward your chest (<85°)",
            "Avoid letting your hips sag or bounce up",
        ],
    },
}


@st.cache_data(show_spinner=False)
def _load_video_b64(video_path: str) -> str:
    """Cache base64-encoded video string for instant rendering."""
    p = Path(video_path)
    if not p.exists():
        return ""
    return base64.b64encode(p.read_bytes()).decode("utf-8")


def _init_voice_pipeline():
    """Initialize the Groq LLM + gTTS voice coaching pipeline once per session."""
    if "voice_pipeline" in st.session_state:
        return
    try:
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key and hasattr(st, "secrets") and "GROQ_API_KEY" in st.secrets:
            api_key = st.secrets["GROQ_API_KEY"]

        api_key = str(api_key).strip()
        if not api_key:
            st.session_state.voice_pipeline = None
            return

        from groq import Groq
        from services.coaching.llm import LLMCoach
        from services.coaching.tts import TextToSpeech
        from services.coaching.voice_pipeline import VoicePipeline

        groq_client = Groq(api_key=api_key, timeout=10.0)
        llm_coach = LLMCoach(groq_client)
        tts = TextToSpeech()
        st.session_state.voice_pipeline = VoicePipeline(llm_coach, tts)
    except Exception:
        st.session_state.voice_pipeline = None


def _start_workout(exercise: str, sets: int, reps: int) -> None:
    """Start a workout session and trigger the initial AI coach cue."""
    st.session_state.plan_exercise = exercise
    st.session_state.exercise_type = exercise
    st.session_state.target_sets = int(sets)
    st.session_state.reps_per_set = int(reps)
    st.session_state.reps = 0
    st.session_state.current_set_reps = 0
    st.session_state.sets_completed = 0
    st.session_state.workout_started = True
    st.session_state.session_started_at = time.time()
    st.session_state.set_cycle_started_at = st.session_state.session_started_at
    st.session_state.session_form_sum = 0
    st.session_state.session_form_count = 0
    st.session_state.live_form_score = 100
    st.session_state.clean_reps = 0
    st.session_state.bad_reps = 0
    st.session_state.tempo_status = "CONTROLLED"
    st.session_state.symmetry_status = "N/A"
    st.session_state.last_workout_summary = None
    st.session_state.last_saved_sets_completed = 0
    st.session_state.last_notified_sets_completed = 0
    st.session_state.last_notified_workout_complete = False
    st.session_state.scroll_to_top_once = True
    st.session_state.audio_to_play = None
    st.session_state.coach_feedback = ""
    st.session_state.active_form_issue = None

    st.rerun()


def _end_workout(exercise: str) -> None:
    """Save any unsaved partial reps, end the active workout session, and trigger closing AI coach cue."""
    total_reps = int(st.session_state.get("reps", 0) or 0)
    reps_per_set = int(st.session_state.get("reps_per_set", 0) or 0)
    last_saved_sets = int(st.session_state.get("last_saved_sets_completed", 0) or 0)
    unsaved_reps = max(0, total_reps - (last_saved_sets * reps_per_set))
    user_id = st.session_state.get("user_id")
    now_ts = time.time()
    session_start = float(st.session_state.get("session_started_at") or st.session_state.get("set_cycle_started_at") or now_ts)
    duration_sec = max(1, int(round(now_ts - session_start)))

    prev_best = 0
    weight_kg = 70.0
    if isinstance(user_id, int):
        prev_rows = get_users_exercises(user_id)
        for r in prev_rows:
            if str(r["exercise_name"]) == exercise:
                prev_best = max(prev_best, int(r["reps"] or 0))
        prof = get_user_profile(user_id)
        weight_kg = float(prof.get("weight_kg", 70.0) or 70.0)

    if unsaved_reps > 0 and isinstance(user_id, int):
        started_at = st.session_state.get("set_cycle_started_at", now_ts)
        time_taken = max(1, int(round(now_ts - started_at)))
        add_exercise(user_id, exercise, unsaved_reps, 0, time_taken)

    form_cnt = int(st.session_state.get("session_form_count", 0) or 0)
    form_sum = int(st.session_state.get("session_form_sum", 0) or 0)
    form_accuracy = round(form_sum / form_cnt) if form_cnt > 0 else 95
    calories = round((total_reps * 0.42 + (duration_sec / 60.0) * 5.0) * (weight_kg / 70.0), 1) if total_reps > 0 or duration_sec >= 5 else 0.0
    sets_done = int(st.session_state.get("sets_completed", 0) or 0) or (1 if total_reps > 0 else 0)

    st.session_state.last_workout_summary = {
        "exercise": exercise,
        "reps": total_reps,
        "clean_reps": int(st.session_state.get("clean_reps", total_reps) or 0),
        "bad_reps": int(st.session_state.get("bad_reps", 0) or 0),
        "sets": sets_done,
        "duration_sec": duration_sec,
        "calories": calories,
        "form_accuracy": form_accuracy,
        "is_pr": total_reps > 0 and total_reps >= prev_best,
    }

    st.session_state.workout_started = False
    st.session_state.scroll_to_top_once = True
    st.session_state.audio_to_play = None
    st.session_state.coach_feedback = ""
    st.session_state.active_form_issue = None

    st.rerun()


def _render_exercise_metrics(exercise: str) -> None:
    """Render live biomechanics and form quality metrics for the active exercise."""
    if exercise == "Squats":
        c1, c2, c3 = st.columns(3)
        c1.metric("Knee Angle", f"{st.session_state.knee_angle}°")
        c2.metric("Back Angle", f"{st.session_state.back_angle}°")
        c3.metric("Depth Status", st.session_state.depth_status)

    elif exercise == "Push-ups":
        c1, c2, c3 = st.columns(3)
        c1.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
        c2.metric("Alignment", st.session_state.body_alignment)
        c3.metric("Hip Position", st.session_state.hip_status)

    elif exercise == "Biceps Curls (Dumbbell)":
        c1, c2, c3 = st.columns(3)
        c1.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
        c2.metric("Shoulder", st.session_state.shoulder_status)
        c3.metric("Swing", st.session_state.swing_status)

    elif exercise == "Shoulder Press":
        c1, c2, c3 = st.columns(3)
        c1.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
        c2.metric("Extension", st.session_state.extension_status)
        c3.metric("Back Arch", st.session_state.back_arch_status)

    elif exercise == "Lunges":
        c1, c2, c3 = st.columns(3)
        c1.metric("Front Knee", f"{st.session_state.front_knee_angle}°")
        c2.metric("Torso Angle", f"{st.session_state.torso_angle}°")
        c3.metric("Balance", st.session_state.balance_status)

    elif exercise == "Jumping Jacks":
        c1, c2, c3 = st.columns(3)
        c1.metric("Arm Angle", f"{st.session_state.arm_angle}°")
        c2.metric("Stance Ratio", f"{st.session_state.stance_ratio}x")
        c3.metric("Form", st.session_state.jack_form)

    elif exercise == "Pull-ups / Chin-ups":
        c1, c2, c3 = st.columns(3)
        c1.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
        c2.metric("Pull Status", st.session_state.pull_status)
        c3.metric("Kip Check", st.session_state.kip_status)

    elif exercise == "Tricep Dips":
        c1, c2, c3 = st.columns(3)
        c1.metric("Elbow Angle", f"{st.session_state.elbow_angle}°")
        c2.metric("Dip Depth", st.session_state.dip_depth)
        c3.metric("Torso Lean", st.session_state.lean_status)

    elif exercise == "Plank Hold":
        c1, c2, c3 = st.columns(3)
        c1.metric("Hold Time", f"{st.session_state.hold_seconds}s")
        c2.metric("Alignment", st.session_state.body_alignment)
        c3.metric("Hip Position", st.session_state.hip_status)

    elif exercise == "Mountain Climbers":
        c1, c2, c3 = st.columns(3)
        c1.metric("Knee Drive", f"{st.session_state.knee_drive_angle}°")
        c2.metric("Active Leg", st.session_state.active_leg)
        c3.metric("Hip Position", st.session_state.hip_status)


@st.cache_data(ttl=300, show_spinner=False)
def _get_github_stars() -> int:
    """Fetch live GitHub star count for thatvivekhingu/Ai-Based-Gym-Coach."""
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/thatvivekhingu/Ai-Based-Gym-Coach",
            headers={"User-Agent": "Ai-Based-Gym-Coach-App"},
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return int(data.get("stargazers_count", 0))
    except Exception:
        return 0


def _render_header(view: str = "workout") -> None:
    """Render compact top bar with branding, Home/Change/Back button, GitHub Star pill, and Play Store–style profile circle."""
    workout_started = st.session_state.get("workout_started", False)
    stars = _get_github_stars()
    username = str(st.session_state.get("username", "A"))
    user_picture = str(st.session_state.get("user_picture", "") or "")
    initial = (username[:1] or "A").upper()

    if user_picture:
        st.markdown(
            f"""
            <style>
            .st-key-nav_profile_btn button {{
                background-image: url("{user_picture}") !important;
                background-size: cover !important;
                background-position: center !important;
                color: transparent !important;
            }}
            .st-key-nav_profile_btn button p {{
                opacity: 0 !important;
            }}
            </style>
            """,
            unsafe_allow_html=True,
        )

    col_title, col_action, col_star, col_profile = st.columns(
        [2.2, 0.9, 0.7, 0.42], vertical_alignment="center", gap="small"
    )
    with col_title:
        st.markdown(
            '<div class="studio-brand">'
            '<span class="studio-bracket">(</span>AI BASED GYM COACH<span class="studio-bracket">)</span>'
            '<span class="pro-v2-pill">PRO COACH v2.0</span>'
            "</div>",
            unsafe_allow_html=True,
        )

    with col_action:
        if view == "profile":
            if st.button("← Workouts", key="nav_home_btn"):
                st.query_params["page"] = "workout"
                st.rerun()
        elif workout_started:
            if st.button("🔄 Change", key="nav_change_ex_btn"):
                _end_workout(st.session_state.get("exercise_type", "Squats"))
        else:
            if st.button("🏠 Home", key="nav_home_btn"):
                st.session_state["stay_on_home"] = True
                st.query_params["page"] = "home"
                st.rerun()

    with col_star:
        st.markdown(
            f'<a class="gh-star-pill" href="https://github.com/thatvivekhingu/Ai-Based-Gym-Coach" '
            f'target="_blank" rel="noopener noreferrer" title="Star on GitHub" '
            f'style="display:inline-flex;align-items:center;gap:6px;width:fit-content;">'
            f'<svg class="gh-icon" width="14" height="14" style="width:14px;height:14px;flex-shrink:0;" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
            f'<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 '
            f'0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 '
            f'1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 '
            f'0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 '
            f'1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 '
            f'3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 '
            f'8c0-4.42-3.58-8-8-8z"/>'
            f"</svg>"
            f'<svg class="star-icon" width="14" height="14" style="width:14px;height:14px;flex-shrink:0;" viewBox="0 0 24 24" fill="rgba(245, 158, 11, 0.25)" stroke="#f59e0b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>'
            f"</svg>"
            f'<span class="star-count">{stars}</span>'
            f"</a>",
            unsafe_allow_html=True,
        )

    with col_profile:
        if st.button(initial, key="nav_profile_btn", help=f"Athlete Profile ({username})"):
            if view == "profile":
                st.query_params["page"] = "workout"
            else:
                st.query_params["page"] = "profile"
            st.rerun()


def _render_workout_studio() -> None:
    """Render the active 2-column camera + live metrics workout studio (stacks on mobile)."""
    from streamlit_webrtc import WebRtcMode, webrtc_streamer
    from services.tracking.metrics import sync_metrics_update
    from services.ui.style_loader import inject_webrtc_styles
    from services.vision.exercise_video_processor import VideoProcessorClass

    exercise = st.session_state.get("exercise_type", "Squats")
    total_reps = st.session_state.get("reps", 0)
    current_set_reps = st.session_state.get("current_set_reps", 0)
    reps_per_set = max(1, int(st.session_state.get("reps_per_set", 10) or 1))
    sets_completed = st.session_state.get("sets_completed", 0)
    target_sets = max(1, int(st.session_state.get("target_sets", 3) or 1))

    st.divider()

    col_cam, col_stats = st.columns([1.35, 1], gap="large")

    with col_cam:
        with st.container(border=True):
            st.markdown(f"#### 📹 Live Camera — {exercise}")
            context = None
            try:
                context = webrtc_streamer(
                    key="exercise-analysis",
                    mode=WebRtcMode.SENDRECV,
                    video_processor_factory=VideoProcessorClass,
                    rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
                    media_stream_constraints={"video": True, "audio": False},
                    async_processing=True,
                )
            except Exception as webrtc_err:
                pyarrow_diag = ""
                try:
                    import pyarrow  # noqa: F401
                except Exception as pa_err:
                    pyarrow_diag = f" (pyarrow check: {pa_err})"
                st.error(
                    f"Camera component failed to initialize: {webrtc_err}{pyarrow_diag}. "
                    "If you just deployed on Streamlit Cloud, open **Manage app → Reboot app** so updated dependencies finish installing."
                )
            if context is not None:
                sync_metrics_update(context)
            inject_webrtc_styles()

    with col_stats:
        @st.fragment(run_every=0.5)
        def _live_stats_panel() -> None:
            if context is not None and getattr(context, "state", None) and context.state.playing:
                sync_metrics_update(context)

            live_reps = st.session_state.get("reps", 0)
            live_set_reps = st.session_state.get("current_set_reps", 0)
            live_sets_done = st.session_state.get("sets_completed", 0)

            with st.container(border=True):
                st.markdown(
                    f'<div class="studio-panel-head">'
                    f'<span class="studio-panel-title">⚡ Live Studio Telemetry</span>'
                    f'<span class="studio-plan-pill">{exercise} • {target_sets}×{reps_per_set}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                clean_reps = int(st.session_state.get("clean_reps", 0) or 0)
                bad_reps = int(st.session_state.get("bad_reps", 0) or 0)
                tempo_txt = st.session_state.get("tempo_status", "CONTROLLED")
                tempo_cls = "bad" if tempo_txt == "TOO FAST" else "good"

                st.markdown(
                    f'<div class="studio-stat-grid">'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Total Reps</div><div class="studio-stat-val accent">{live_reps}</div></div>'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Set Reps</div><div class="studio-stat-val">{live_set_reps}/{reps_per_set}</div></div>'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Sets Done</div><div class="studio-stat-val">{live_sets_done}/{target_sets}</div></div>'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Clean Reps</div><div class="studio-stat-val good">{clean_reps}</div></div>'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Form-Break</div><div class="studio-stat-val bad">{bad_reps}</div></div>'
                    f'<div class="studio-stat-tile"><div class="studio-stat-label">Tempo</div><div class="studio-stat-val {tempo_cls}" style="font-size:0.95rem;">{tempo_txt}</div></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                rep_pct = int(min(1.0, live_set_reps / reps_per_set) * 100)
                set_pct = int(min(1.0, live_sets_done / target_sets) * 100)
                live_form = max(0, min(100, int(st.session_state.get("live_form_score", 100))))
                form_cls = "green" if live_form >= 80 else "warn"

                st.markdown(
                    f'<div class="studio-bar-row"><div class="studio-bar-meta"><span>Current Set</span><span>{rep_pct}%</span></div><div class="studio-bar-track"><div class="studio-bar-fill" style="width:{rep_pct}%"></div></div></div>'
                    f'<div class="studio-bar-row"><div class="studio-bar-meta"><span>Overall Workout</span><span>{set_pct}%</span></div><div class="studio-bar-track"><div class="studio-bar-fill cyan" style="width:{set_pct}%"></div></div></div>'
                    f'<div class="studio-bar-row"><div class="studio-bar-meta"><span>Live Form Score</span><span>{live_form}%</span></div><div class="studio-bar-track"><div class="studio-bar-fill {form_cls}" style="width:{live_form}%"></div></div></div>',
                    unsafe_allow_html=True,
                )

                pose_ok = st.session_state.get("live_pose_detected", True)
                bad_lms = st.session_state.get("bad_landmarks", [])
                if not pose_ok:
                    st.markdown('<div class="studio-landmark-pill bad">⚠️ NO POSE LOCKED — Step back so your full body is visible.</div>', unsafe_allow_html=True)
                elif bad_lms:
                    joined = "<br>".join(f"🔴 {item}" for item in bad_lms)
                    st.markdown(f'<div class="studio-landmark-pill bad">{joined}</div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="studio-landmark-pill ok">🟢 All Tracked Landmarks Aligned — Clean form!</div>', unsafe_allow_html=True)

                st.markdown("##### 📐 Biomechanics")
                _render_exercise_metrics(exercise)

        _live_stats_panel()

        if st.button("⏹ End Workout / End Session", type="primary", use_container_width=True, key="main_end_session_btn"):
            _end_workout(exercise)


def _render_exercise_card(ex_name: str, selected_sets: int, selected_reps: int, ex_num: int = 1) -> None:
    """Render a Pro Coach 2.0 exercise card with muscle tag, pose-tracked video, and Start CTA."""
    guide = EXERCISE_GUIDE.get(ex_name, {})
    tag_map = {
        "Squats": "QUADS · LOWER BODY",
        "Push-ups": "CHEST · UPPER BODY",
        "Biceps Curls (Dumbbell)": "BICEPS · ARMS",
        "Shoulder Press": "DELTOIDS · SHOULDERS",
        "Lunges": "QUADS · GLUTES",
        "Jumping Jacks": "FULL-BODY · CARDIO",
        "Pull-ups / Chin-ups": "LATS · BACK",
        "Tricep Dips": "TRICEPS · ARMS",
        "Plank Hold": "CORE · STABILITY",
        "Mountain Climbers": "CORE · CARDIO",
    }
    muscle_tag = tag_map.get(ex_name, "FULL BODY")
    with st.container(border=True):
        st.markdown(
            f'<div class="ex-card-header">'
            f'<span class="ex-card-title"><span class="ex-num-badge">{ex_num:02d}</span>{ex_name}</span>'
            f'<span class="ex-muscle-tag">{muscle_tag}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

        vid_rel = guide.get("video", "")
        if vid_rel and Path(vid_rel).exists():
            static_url = f"app/{vid_rel}"
            st.markdown(
                f'<div class="guide-video-wrap">'
                f'<div class="pose-hud-badge"><span class="pose-hud-dot"></span><span>AI POSE TRACKING · ACTIVE</span></div>'
                f'<video class="lazy-guide-video" src="{static_url}" muted loop playsinline preload="none"></video>'
                f"</div>",
                unsafe_allow_html=True,
            )

        if guide:
            st.caption(f"🎯 {guide.get('focus', '')}")
            c_guide, c_start = st.columns([1.05, 1], gap="small", vertical_alignment="center")
            with c_guide:
                with st.expander("📋 View Form Guide", expanded=False):
                    st.caption(f"**Target Muscles:** {guide['focus']}")
                    st.info(f"📷 **Camera Setup:** {guide['camera']}")
                    st.markdown("**Key Form Tips:**")
                    for tip in guide["tips"]:
                        st.markdown(f"- {tip}")
            with c_start:
                if st.button("▶ START", type="primary", use_container_width=True, key=f"start_ex_{ex_name}"):
                    _start_workout(ex_name, selected_sets, selected_reps)
        else:
            if st.button("▶ START", type="primary", use_container_width=True, key=f"start_ex_{ex_name}"):
                _start_workout(ex_name, selected_sets, selected_reps)


def _render_user_profile() -> None:
    """Render modern Athlete Profile hub for both Guest/Normal and Google-authenticated users."""
    username = str(st.session_state.get("username", "Athlete"))
    user_id = st.session_state.get("user_id", 0)
    user_email = str(st.session_state.get("user_email", "") or "")
    user_picture = str(st.session_state.get("user_picture", "") or "")
    is_google = st.session_state.get("auth_provider") == "google"

    profile = get_user_profile(user_id) if isinstance(user_id, int) else {
        "fitness_goal": "💪 Muscle Building",
        "age": 22,
        "weight_kg": 70.0,
        "height_cm": 172.0,
        "daily_rep_goal": 50,
        "phone": "",
    }
    goal = str(st.session_state.get("workout_goal") or profile["fitness_goal"])
    phone_val = str(profile.get("phone", "") or "")

    rows = get_users_exercises(user_id) if isinstance(user_id, int) else []
    total_reps = sum(int(r["reps"] or 0) for r in rows)
    total_sets = sum(int(r["sets"] or 0) for r in rows)
    total_time = sum(int(r["time"] or 0) for r in rows)

    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    today_reps = sum(
        int(r["reps"] or 0)
        for r in rows
        if str(r["created_at"] or "").startswith(today_str)
    )
    daily_goal = max(1, int(profile.get("daily_rep_goal", 50)))
    daily_pct = int(min(1.0, today_reps / daily_goal) * 100)

    height_m = max(0.5, float(profile.get("height_cm", 172.0)) / 100.0)
    bmi = round(float(profile.get("weight_kg", 70.0)) / (height_m ** 2), 1)
    bmi_tag = "Normal" if 18.5 <= bmi < 25 else ("Underweight" if bmi < 18.5 else "Elevated")

    if total_reps >= 1500:
        rank_label = "👑 ELITE"
    elif total_reps >= 750:
        rank_label = "🥇 GOLD"
    elif total_reps >= 300:
        rank_label = "🥈 SILVER"
    elif total_reps >= 100:
        rank_label = "🥉 BRONZE"
    else:
        rank_label = "⚡ ROOKIE"

    fav_ex = "—"
    if rows:
        counts: dict[str, int] = {}
        for r in rows:
            ex_n = str(r["exercise_name"])
            counts[ex_n] = counts.get(ex_n, 0) + int(r["reps"] or 0)
        fav_ex = max(counts, key=counts.get)

    initial = (username[:1] or "A").upper()
    avatar_html = (
        f'<img class="athlete-avatar-lg" src="{user_picture}" alt="{username}" />'
        if user_picture
        else f'<div class="athlete-avatar-fallback-lg">{initial}</div>'
    )
    contact_parts = [f"ID #{user_id}"]
    if user_email:
        contact_parts.append(user_email)
    if phone_val:
        contact_parts.append(f"📱 {phone_val}")
    if not user_email and not phone_val:
        contact_parts.append(f"@{username.lower().replace(' ', '_')}")
    id_line = " &nbsp;•&nbsp; ".join(contact_parts)
    badge_label = "GOOGLE VERIFIED" if is_google else "GUEST ATHLETE"

    mins, secs = divmod(total_time, 60)
    time_label = f"{mins}m {secs}s" if mins else f"{secs}s"

    date_set = sorted({str(r["created_at"] or "")[:10] for r in rows if r["created_at"]}, reverse=True)
    streak = 0
    if date_set:
        today_d = datetime.datetime.now(datetime.timezone.utc).date()
        cursor = today_d
        dates_parsed = {datetime.date.fromisoformat(d) for d in date_set if len(d) == 10}
        if cursor not in dates_parsed and (cursor - datetime.timedelta(days=1)) in dates_parsed:
            cursor = cursor - datetime.timedelta(days=1)
        while cursor in dates_parsed:
            streak += 1
            cursor -= datetime.timedelta(days=1)

    bmi_ring_color = "#4ade80" if bmi_tag == "Normal" else ("#38bdf8" if bmi_tag == "Underweight" else "#fbbf24")
    bmi_ring_pct = min(100, max(15, int((bmi / 32.0) * 100)))
    ring_dash = round(bmi_ring_pct * 1.13, 1)

    # Top Profile Action Bar (Streak + Workouts + Sign Out — no Dashboard/Analytics/Community tabs)
    top_l, top_w, top_out = st.columns([3.2, 1, 1], vertical_alignment="center")
    with top_l:
        st.markdown(f'<span class="streak-pill">🔥 {streak} DAY STREAK</span>', unsafe_allow_html=True)
    with top_w:
        if st.button("🏋️ Workouts", key="profile_back_workout_btn", use_container_width=True):
            st.query_params["page"] = "workout"
            st.rerun()
    with top_out:
        btn_label = "🚪 Sign Out" if is_google else "🔄 Switch"
        if st.button(btn_label, key="profile_signout_btn", use_container_width=True):
            for k in ("username", "user_email", "user_picture", "user_id", "auth_provider", "google_login_pending", "stay_on_home"):
                st.session_state.pop(k, None)
            st.query_params["page"] = "home"
            if is_google:
                try:
                    st.logout()
                except Exception:
                    st.rerun()
            else:
                st.rerun()

    st.markdown("")

    # 2-Column Bento Layout (Left: Athlete Sidebar, Right: Body & Goals / History + AI Insight)
    col_left, col_right = st.columns([1.05, 1.85], gap="large")

    with col_left:
        st.markdown(
            f'<div class="bento-id-card">'
            f'<div class="athlete-hero-row" style="margin-bottom:0;">'
            f'{avatar_html}'
            f'<div class="profile-meta">'
            f'<div class="profile-name-line">'
            f'<span class="profile-name" style="font-size:1.2rem;">{username}</span>'
            f'</div>'
            f'<div class="profile-name-line" style="margin-top:3px;">'
            f'<span class="profile-badge">✓ {badge_label}</span>'
            f'<span class="athlete-rank-pill">{rank_label}</span>'
            f'</div>'
            f'<div class="profile-id" style="margin-top:4px;">{id_line}</div>'
            f'<div class="profile-stats"><span>{goal}</span> &nbsp;•&nbsp; Top: <strong>{fav_ex}</strong></div>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div class="bento-kpi-grid">'
            f'<div class="bento-kpi-card">'
            f'<div class="bento-kpi-top"><span>LIFETIME REPS</span><span>📈</span></div>'
            f'<div class="bento-kpi-val">{total_reps}</div>'
            f'<div class="bento-kpi-bar"></div>'
            f'</div>'
            f'<div class="bento-kpi-card">'
            f'<div class="bento-kpi-top"><span>TOTAL SETS</span><span>🏋️</span></div>'
            f'<div class="bento-kpi-val">{total_sets}</div>'
            f'</div>'
            f'<div class="bento-kpi-card">'
            f'<div class="bento-kpi-top"><span>ACTIVE TIME</span><span>⏱️</span></div>'
            f'<div class="bento-kpi-val">{time_label}</div>'
            f'</div>'
            f'<div class="bento-kpi-card">'
            f'<div class="bento-kpi-top"><span>BMI ({bmi_tag.upper()})</span><span></span></div>'
            f'<div class="bento-bmi-row">'
            f'<div><div class="bento-kpi-val" style="color:{bmi_ring_color};margin-top:0;">{bmi}</div>'
            f'<div style="font-size:11px;color:{bmi_ring_color};font-weight:600;">{bmi_tag} Range</div></div>'
            f'<svg width="44" height="44" viewBox="0 0 44 44">'
            f'<circle cx="22" cy="22" r="18" fill="none" stroke="rgba(255,255,255,0.1)" stroke-width="4"/>'
            f'<circle cx="22" cy="22" r="18" fill="none" stroke="{bmi_ring_color}" stroke-width="4" '
            f'stroke-dasharray="{ring_dash} 113.1" stroke-linecap="round" transform="rotate(-90 22 22)"/>'
            f'</svg>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        goal_hint = "✨ Ready to start your first set?" if today_reps == 0 else (
            "🔥 Daily rep goal smashed!" if daily_pct >= 100 else "💪 Keep pushing — almost there!"
        )
        st.markdown(
            f'<div class="bento-goal-card">'
            f'<div class="studio-bar-meta"><span>TODAY\'S REP GOAL</span><span>{daily_pct}%</span></div>'
            f'<div style="font-size:1rem;font-weight:700;color:#f8fafc;margin-bottom:8px;">{today_reps} / {daily_goal} reps</div>'
            f'<div class="studio-bar-track"><div class="studio-bar-fill" style="width:{daily_pct}%"></div></div>'
            f'<div style="font-size:11px;color:#9ca3af;margin-top:8px;">{goal_hint}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with col_right:
        with st.container(border=True):
            tab_goals, tab_hist = st.tabs(["⚙️ BODY & FITNESS GOALS", "📅 WORKOUT HISTORY"])
            with tab_goals:
                f_col, ins_col = st.columns([2.05, 1], gap="medium")
                with f_col:
                    goal_options = ["💪 Muscle Building", "🔥 Weight Loss", "🏋️ Strength", "⚡ General Fitness"]
                    curr_idx = goal_options.index(goal) if goal in goal_options else 0
                    with st.form("profile_edit_form"):
                        c1, c2 = st.columns(2)
                        with c1:
                            new_goal = st.selectbox("Fitness Goal", goal_options, index=curr_idx)
                            new_age = st.number_input("Age", min_value=10, max_value=100, value=int(profile["age"]), step=1)
                            new_daily = st.number_input("Daily Rep Goal", min_value=10, max_value=1000, value=int(profile["daily_rep_goal"]), step=10)
                        with c2:
                            new_weight = st.number_input("Weight (kg)", min_value=25.0, max_value=250.0, value=float(profile["weight_kg"]), step=0.5)
                            new_height = st.number_input("Height (cm)", min_value=100.0, max_value=240.0, value=float(profile["height_cm"]), step=1.0)
                            new_phone = st.text_input("Phone Number", value=phone_val, placeholder="e.g. +91 98765 43210", max_chars=20)

                        if st.form_submit_button("💾 Save Athlete Profile", type="primary", use_container_width=True):
                            if isinstance(user_id, int):
                                upsert_user_profile(user_id, new_goal, new_age, new_weight, new_height, new_daily, phone=new_phone.strip())
                            st.session_state["workout_goal"] = new_goal
                            st.success("Profile updated!")
                            st.rerun()

                with ins_col:
                    clean_goal_txt = goal.split(" ", 1)[-1] if " " in goal else goal
                    clean_rank_txt = rank_label.split(" ", 1)[-1].title() if " " in rank_label else rank_label
                    st.markdown(
                        f'<div class="coach-insight-card">'
                        f'<div class="coach-insight-title">✨ AI COACH INSIGHT</div>'
                        f'<div class="coach-insight-text">'
                        f'Current plan: <strong>{clean_goal_txt}</strong>. Daily target: <strong>{daily_goal} reps</strong>. '
                        f'Maintain consistency to boost your <strong>{clean_rank_txt}</strong> ranking.'
                        f'</div>'
                        f'<svg viewBox="0 0 180 54" width="100%" height="54">'
                        f'<defs><linearGradient id="spFill" x1="0" y1="0" x2="0" y2="1">'
                        f'<stop offset="0%" stop-color="#f59e0b" stop-opacity="0.35"/>'
                        f'<stop offset="100%" stop-color="#f59e0b" stop-opacity="0.0"/>'
                        f'</linearGradient></defs>'
                        f'<path d="M4,44 C26,42 36,30 56,34 C76,38 92,16 116,24 C138,31 154,14 174,18 L174,52 L4,52 Z" fill="url(#spFill)"/>'
                        f'<path d="M4,44 C26,42 36,30 56,34 C76,38 92,16 116,24 C138,31 154,14 174,18" fill="none" stroke="#f59e0b" stroke-width="2.5" stroke-linecap="round"/>'
                        f'<circle cx="174" cy="18" r="4.5" fill="#fbbf24" stroke="#0a0a0a" stroke-width="1.5"/>'
                        f'</svg>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

            with tab_hist:
                _render_workout_history()


def _render_profile_page() -> None:
    """Render the dedicated Athlete Profile page with hero hub, goal editor, and history tabs."""
    st.divider()
    _render_user_profile()


def _render_workout_summary_card() -> None:
    """Render post-workout Session Summary card if a session just ended."""
    summary = st.session_state.get("last_workout_summary")
    if not summary:
        return

    with st.container(border=True):
        top_l, top_r = st.columns([4, 1], vertical_alignment="center")
        with top_l:
            pr_badge = ' &nbsp;<span class="tip-pill">🏆 NEW PERSONAL BEST</span>' if summary.get("is_pr") else ""
            st.markdown(f"#### 🎉 Session Summary — {summary['exercise']}{pr_badge}", unsafe_allow_html=True)
        with top_r:
            if st.button("✕ Dismiss", key="dismiss_summary_btn", use_container_width=True):
                st.session_state.last_workout_summary = None
                st.rerun()

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Total Reps", f"{summary['reps']}")
        s2.metric("Clean / Bad", f"{summary.get('clean_reps', summary['reps'])} / {summary.get('bad_reps', 0)}")
        s3.metric("Calories Burned", f"{summary['calories']} kcal")
        s4.metric("Form Accuracy", f"{summary['form_accuracy']}%")
        st.caption(f"Sets Completed: **{summary['sets']}** &nbsp;|&nbsp; Session Duration: **{summary['duration_sec']}s**")


def _render_pr_and_charts() -> None:
    """Render Personal Records strip and interactive weekly progress charts at top of Exercise page."""
    import pandas as pd

    user_id = st.session_state.get("user_id", 0)
    if not isinstance(user_id, int):
        return

    rows = get_users_exercises(user_id)
    total_reps = sum(int(r["reps"] or 0) for r in rows)
    total_time = sum(int(r["time"] or 0) for r in rows)

    date_set = sorted({str(r["created_at"] or "")[:10] for r in rows if r["created_at"]}, reverse=True)
    streak = 0
    if date_set:
        today = datetime.datetime.now(datetime.timezone.utc).date()
        cursor = today
        dates_parsed = {datetime.date.fromisoformat(d) for d in date_set if len(d) == 10}
        if cursor not in dates_parsed and (cursor - datetime.timedelta(days=1)) in dates_parsed:
            cursor = cursor - datetime.timedelta(days=1)
        while cursor in dates_parsed:
            streak += 1
            cursor -= datetime.timedelta(days=1)

    best_ex_label = "—"
    if rows:
        by_ex: dict[str, int] = {}
        for r in rows:
            ex_n = str(r["exercise_name"])
            by_ex[ex_n] = by_ex.get(ex_n, 0) + int(r["reps"] or 0)
        top_ex = max(by_ex, key=by_ex.get)
        best_ex_label = f"{top_ex.split(' ')[0]} ({by_ex[top_ex]})"

    mins, secs = divmod(total_time, 60)
    time_label = f"{mins}m {secs}s" if mins else f"{secs}s"

    st.markdown(
        f'<div class="pr-strip-grid">'
        f'<div class="studio-stat-tile"><div class="studio-stat-label">🔥 Current Streak</div><div class="studio-stat-val accent">{streak} Day{"s" if streak != 1 else ""}</div></div>'
        f'<div class="studio-stat-tile"><div class="studio-stat-label">🏆 Lifetime Reps</div><div class="studio-stat-val">{total_reps}</div></div>'
        f'<div class="studio-stat-tile"><div class="studio-stat-label">⏱️ Active Time</div><div class="studio-stat-val">{time_label}</div></div>'
        f'<div class="studio-stat-tile"><div class="studio-stat-label">⚡ Top Exercise</div><div class="studio-stat-val" style="font-size:1.05rem;">{best_ex_label}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if rows:
        with st.expander("📊 Weekly Volume & Exercise Breakdown", expanded=False):
            today_d = datetime.datetime.now(datetime.timezone.utc).date()
            last_7 = [(today_d - datetime.timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
            daily_map = {d: 0 for d in last_7}
            ex_map: dict[str, int] = {}
            for r in rows:
                d_str = str(r["created_at"] or "")[:10]
                rep_v = int(r["reps"] or 0)
                if d_str in daily_map:
                    daily_map[d_str] += rep_v
                ex_n = str(r["exercise_name"])
                ex_map[ex_n] = ex_map.get(ex_n, 0) + rep_v

            ch1, ch2 = st.columns(2)
            with ch1:
                st.caption("Last 7 Days Reps")
                df_week = pd.DataFrame({"Day": [d[5:] for d in last_7], "Reps": [daily_map[d] for d in last_7]}).set_index("Day")
                st.bar_chart(df_week, color="#f5a623", height=220)
            with ch2:
                st.caption("Reps by Exercise")
                df_ex = pd.DataFrame({"Exercise": list(ex_map.keys()), "Reps": list(ex_map.values())}).set_index("Exercise")
                st.bar_chart(df_ex, color="#00d2ff", height=220)


def _render_pre_workout_dashboard() -> None:
    """Render exercise-first Workout Setup with PR strip, summary card, and 2-per-row video cards."""
    st.divider()
    _render_workout_summary_card()
    _render_pr_and_charts()
    st.markdown("### 🏋️ Choose Your Exercise")
    st.caption("10 AI Pose-Tracked exercises available. Configure your session target below and start tracking.")

    with st.container(border=True):
        st.markdown('<span class="tip-pill">SESSION TARGETS & MUSCLE FILTERS</span>', unsafe_allow_html=True)
        c_sets, c_reps, c_cat = st.columns([0.9, 0.9, 2.6], vertical_alignment="bottom")
        with c_sets:
            selected_sets = st.number_input("Sets", min_value=1, max_value=50, key="plan_sets", step=1)
        with c_reps:
            selected_reps = st.number_input("Reps per Set", min_value=1, max_value=50, key="plan_reps", step=1)
        with c_cat:
            cat_choice = st.segmented_control(
                "Muscle Focus",
                ["All (10)", "Upper Body", "Lower Body", "Core", "Cardio"],
                default="All (10)",
                key="exercise_filter_cat",
            ) or "All (10)"

    category_map = {
        "Upper Body": {"Push-ups", "Biceps Curls (Dumbbell)", "Shoulder Press", "Pull-ups / Chin-ups", "Tricep Dips"},
        "Lower Body": {"Squats", "Lunges"},
        "Core": {"Plank Hold", "Mountain Climbers"},
        "Cardio": {"Jumping Jacks", "Mountain Climbers"},
    }
    filtered_exercises = (
        EXERCISE_OPTIONS if cat_choice.startswith("All") else [ex for ex in EXERCISE_OPTIONS if ex in category_map.get(cat_choice, set())]
    )

    page_size = 4
    total_items = len(filtered_exercises)
    total_pages = max(1, (total_items + page_size - 1) // page_size)
    if st.session_state.get("_ex_filter_prev") != cat_choice:
        st.session_state["_ex_filter_prev"] = cat_choice
        st.session_state["ex_page_idx"] = 0
    curr_page = min(max(0, int(st.session_state.get("ex_page_idx", 0) or 0)), total_pages - 1)
    start_idx = curr_page * page_size
    end_idx = min(start_idx + page_size, total_items)
    page_exercises = filtered_exercises[start_idx:end_idx]

    p_info, p_prev, p_next = st.columns([3.2, 0.7, 0.7], vertical_alignment="center")
    with p_info:
        st.caption(f"Showing **{start_idx + 1}–{end_idx}** of **{total_items}** Exercises &nbsp;•&nbsp; Page **{curr_page + 1}** of **{total_pages}**")
    with p_prev:
        if st.button("← Previous", key="ex_prev_btn", disabled=(curr_page == 0), use_container_width=True):
            st.session_state["ex_page_idx"] = curr_page - 1
            st.rerun()
    with p_next:
        if st.button("Next →", key="ex_next_btn", disabled=(curr_page >= total_pages - 1), use_container_width=True):
            st.session_state["ex_page_idx"] = curr_page + 1
            st.rerun()

    col_grid, col_dir = st.columns([2.45, 1], gap="large")
    with col_grid:
        for idx in range(0, len(page_exercises), 2):
            cols = st.columns(2, gap="large")
            with cols[0]:
                ex0 = page_exercises[idx]
                _render_exercise_card(ex0, selected_sets, selected_reps, ex_num=EXERCISE_OPTIONS.index(ex0) + 1)
            if idx + 1 < len(page_exercises):
                with cols[1]:
                    ex1 = page_exercises[idx + 1]
                    _render_exercise_card(ex1, selected_sets, selected_reps, ex_num=EXERCISE_OPTIONS.index(ex1) + 1)

    with col_dir:
        with st.container(border=True):
            st.markdown('<div class="dir-header"><span>EXERCISE DIRECTORY</span><span>10 TOTAL</span></div>', unsafe_allow_html=True)
            dir_tags = {
                "Squats": "QUADS", "Push-ups": "CHEST", "Biceps Curls (Dumbbell)": "BICEPS",
                "Shoulder Press": "DELTS", "Lunges": "GLUTES", "Jumping Jacks": "CARDIO",
                "Pull-ups / Chin-ups": "BACK", "Tricep Dips": "TRICEPS", "Plank Hold": "CORE",
                "Mountain Climbers": "HIIT",
            }
            for d_idx, ex_item in enumerate(EXERCISE_OPTIONS, start=1):
                d_l, d_r = st.columns([3.2, 1], vertical_alignment="center")
                with d_l:
                    st.markdown(
                        f'<div class="dir-item-row">'
                        f'<div class="dir-item-left"><span class="dir-num">{d_idx:02d}</span><span class="dir-name">{ex_item}</span></div>'
                        f'<span class="dir-tag">{dir_tags.get(ex_item, "GYM")}</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with d_r:
                    if st.button("▶", key=f"dir_go_{ex_item}", help=f"Start {ex_item}", use_container_width=True):
                        _start_workout(ex_item, selected_sets, selected_reps)

    st.markdown(
        '<div class="coach-status-bar">'
        '<span>🤖 <strong>AI Coach Assistant:</strong> Live 33-landmark pose tracking &amp; bilateral angle analysis ready.</span>'
        '<span style="color:#fbbf24;font-weight:700;">PRO COACH v2.0</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    components.html(
        """
        <script>
        (function () {
            try {
                const pDoc = window.parent.document;
                const vids = Array.from(pDoc.querySelectorAll("video.lazy-guide-video"));
                if (!vids.length) return;
                if ("IntersectionObserver" in window.parent) {
                    const io = new window.parent.IntersectionObserver(function (entries) {
                        entries.forEach(function (entry) {
                            const v = entry.target;
                            if (entry.isIntersecting) {
                                v.play().catch(function () {});
                            } else {
                                v.pause();
                            }
                        });
                    }, { threshold: 0.15 });
                    vids.forEach(function (v) { io.observe(v); });
                } else {
                    vids.slice(0, 2).forEach(function (v) { v.play().catch(function () {}); });
                }
            } catch (e) {}
        })();
        </script>
        """,
        height=0,
    )


def _render_workout_history() -> None:
    """Render workout summary KPIs and aggregated history table."""
    import pandas as pd

    user_id = st.session_state.get("user_id", 0)
    if not isinstance(user_id, int):
        st.info("Sign in with a valid profile to view your workout history.")
        return

    history_rows = get_users_exercises(user_id)
    arr = [
        {
            "Exercise": row["exercise_name"],
            "Reps": row["reps"],
            "Sets": row["sets"],
            "Time (sec)": row["time"],
            "Date": row["created_at"],
        }
        for row in history_rows
    ]

    df = pd.DataFrame(arr)
    if df.empty:
        st.info("No workout history yet. Complete your first set to see your progress here!")
        return

    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    agg_df = (
        df.groupby(["Exercise", "Date"])
        .agg({"Reps": "sum", "Sets": "sum", "Time (sec)": "sum"})
        .reset_index()
        .sort_values(by="Date", ascending=False)
    )

    k1, k2, k3 = st.columns(3)
    k1.metric("Total Reps Logged", f"{int(agg_df['Reps'].sum())}")
    k2.metric("Total Sets Completed", f"{int(agg_df['Sets'].sum())}")
    k3.metric("Total Active Time", f"{int(agg_df['Time (sec)'].sum())}s")

    st.markdown("")
    st.dataframe(agg_df, use_container_width=True, hide_index=True)


def main(view: str = "workout"):
    load_css(os.path.join(os.getcwd(), "static", "style.css"))
    inject_local_font(os.path.join(os.getcwd(), "static", "AdobeClean.otf"), "AdobeClean")

    init_db()

    if not st.session_state.get("username") or not isinstance(st.session_state.get("user_id"), int):
        if not sync_google_user_to_session():
            st.query_params["page"] = "home"
            st.rerun()

    initial_session_defaults()

    workout_started = st.session_state.get("workout_started", False)

    if st.session_state.pop("scroll_to_top_once", False):
        components.html(
            """
            <script>
            function scrollTopNow() {
                try {
                    const pDoc = window.parent.document;
                    const brand = pDoc.querySelector(".studio-brand");
                    if (brand) brand.scrollIntoView({ block: "start" });
                    pDoc.querySelectorAll("*").forEach(function (el) {
                        if (el.scrollTop && el.scrollTop > 0) el.scrollTop = 0;
                    });
                    window.parent.scrollTo(0, 0);
                } catch (e) {}
            }
            scrollTopNow();
            setTimeout(scrollTopNow, 60);
            setTimeout(scrollTopNow, 220);
            </script>
            """,
            height=0,
        )

    _render_header(view=view)

    if view == "profile":
        _render_profile_page()
    elif workout_started:
        _render_workout_studio()
        st.divider()
        with st.expander("📅 View Workout History", expanded=False):
            _render_workout_history()
    else:
        _render_pre_workout_dashboard()
        st.divider()
        with st.expander("📊 Workout History", expanded=False):
            _render_workout_history()

    st.markdown(
        '<div class="app-footer">Created by Vivek Hingu</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    page = st.query_params.get("page", "home")
    route_slot = st.empty()
    if st.session_state.get("_active_route") != page:
        st.session_state["_active_route"] = page
        route_slot.empty()

    with route_slot.container():
        if page == "home":
            show_landing()
        elif page == "profile":
            main(view="profile")
        else:
            main(view="workout")
