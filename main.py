import base64
import os
import time
from pathlib import Path
import pandas as pd
import streamlit as st
from groq import Groq
from streamlit_webrtc import WebRtcMode, webrtc_streamer

from landing import show_landing
from services.auth.login_wall import render_login_wall
from services.coaching.llm import LLMCoach
from services.coaching.tts import TextToSpeech
from services.coaching.voice_pipeline import VoicePipeline, autoplay_audio
from services.config.workout_config import EXERCISE_OPTIONS
from services.persistence.exercise_repository import add_exercise, get_users_exercises, init_db
from services.state.session_defaults import initial_session_defaults
from services.tracking.metrics import sync_metrics_update
from services.ui.style_loader import inject_local_font, inject_webrtc_styles, load_css
from services.vision.exercise_video_processor import VideoProcessorClass

st.set_page_config(
    page_icon="🏋️‍♀️",
    page_title="AI Based Gym Coach",
    initial_sidebar_state="expanded",
    layout="wide",
)

EXERCISE_GUIDE = {
    "Squats": {
        "focus": "Quads, Glutes & Core",
        "camera": "Side or 45° angle showing full body from head to feet.",
        "image": "static/squat-guide.jpg",
        "tips": [
            "Keep your chest up and back neutral",
            "Push knees out in line with toes",
            "Lower until thighs are parallel to the floor",
        ],
    },
    "Push-ups": {
        "focus": "Chest, Shoulders & Triceps",
        "camera": "Side view showing your full plank line from shoulders to ankles.",
        "image": "static/pushup-guide.jpg",
        "tips": [
            "Maintain a straight line from head to heels",
            "Keep elbows at ~45° from your torso",
            "Avoid letting your hips sag or pike up",
        ],
    },
    "Biceps Curls (Dumbbell)": {
        "focus": "Biceps & Forearms",
        "camera": "Front or slight side angle with upper body clearly visible.",
        "image": "static/bicep-curl-guide.jpg",
        "tips": [
            "Pin your elbows close to your ribs",
            "Avoid swinging your torso for momentum",
            "Control the lowering phase slowly",
        ],
    },
    "Shoulder Press": {
        "focus": "Deltoids & Triceps",
        "camera": "Front view showing waist to overhead full arm extension.",
        "image": "static/shoulder-press-guide.jpg",
        "tips": [
            "Brace your core to avoid excessive lower-back arch",
            "Press straight overhead until arms lock out",
            "Lower dumbbells smoothly to shoulder level",
        ],
    },
    "Lunges": {
        "focus": "Quads, Hamstrings & Balance",
        "camera": "Side view capturing both legs and torso posture.",
        "image": "static/lunge-guide.jpg",
        "tips": [
            "Keep your torso upright throughout the rep",
            "Step far enough so front knee stays over ankle",
            "Drive back up through your front heel",
        ],
    },
}


def _init_voice_pipeline():
    """Initialize the Groq LLM + gTTS voice coaching pipeline once per session."""
    if "voice_pipeline" in st.session_state:
        return
    try:
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key and hasattr(st, "secrets") and "GROQ_API_KEY" in st.secrets:
            api_key = st.secrets["GROQ_API_KEY"]

        groq_client = Groq(api_key=api_key)
        llm_coach = LLMCoach(groq_client)
        tts = TextToSpeech()
        st.session_state.voice_pipeline = VoicePipeline(llm_coach, tts)
    except Exception:
        st.session_state.voice_pipeline = None


def _start_workout(exercise: str, sets: int, reps: int) -> None:
    """Start a workout session and trigger the initial AI coach cue."""
    st.session_state.exercise_type = exercise
    st.session_state.target_sets = int(sets)
    st.session_state.reps_per_set = int(reps)
    st.session_state.reps = 0
    st.session_state.current_set_reps = 0
    st.session_state.sets_completed = 0
    st.session_state.workout_started = True
    st.session_state.set_cycle_started_at = time.time()
    st.session_state.last_saved_sets_completed = 0
    st.session_state.last_notified_sets_completed = 0
    st.session_state.last_notified_workout_complete = False

    if st.session_state.get("voice_pipeline"):
        result = st.session_state.voice_pipeline.process_event(
            event="workout_started",
            exercise=exercise,
            metrics={},
        )
        if result:
            st.session_state.audio_to_play, st.session_state.coach_feedback = result

    st.rerun()


def _end_workout(exercise: str) -> None:
    """Save any unsaved partial reps, end the active workout session, and trigger closing AI coach cue."""
    total_reps = int(st.session_state.get("reps", 0) or 0)
    reps_per_set = int(st.session_state.get("reps_per_set", 0) or 0)
    last_saved_sets = int(st.session_state.get("last_saved_sets_completed", 0) or 0)
    unsaved_reps = max(0, total_reps - (last_saved_sets * reps_per_set))

    if unsaved_reps > 0:
        user_id = st.session_state.get("user_id")
        if isinstance(user_id, int):
            now_ts = time.time()
            started_at = st.session_state.get("set_cycle_started_at", now_ts)
            time_taken = max(1, int(round(now_ts - started_at)))
            add_exercise(user_id, exercise, unsaved_reps, 0, time_taken)

    st.session_state.workout_started = False

    if st.session_state.get("voice_pipeline"):
        result = st.session_state.voice_pipeline.process_event(
            event="workout_completed",
            exercise=exercise,
            metrics={},
        )
        if result:
            st.session_state.audio_to_play, st.session_state.coach_feedback = result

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


def _render_header() -> None:
    """Render top navigation and user profile bar."""
    username = st.session_state.get("username", "Athlete")
    goal = st.session_state.get("workout_goal", "⚡ General Fitness")

    col_title, col_actions = st.columns([3, 1.4], vertical_alignment="center")
    with col_title:
        st.markdown("## 🏋️‍♂️ AI Based Gym Coach")
        st.caption("Real-time pose detection with proactive AI voice coaching")

    with col_actions:
        st.markdown(
            f'<div style="text-align:right; margin-bottom:8px;">'
            f'<span class="user-pill">👤 {username} &nbsp;•&nbsp; {goal}</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        btn_home, btn_logout = st.columns(2)
        with btn_home:
            if st.button("🏠 Home", use_container_width=True, key="nav_home_btn"):
                st.query_params["page"] = "home"
                st.rerun()
        with btn_logout:
            if st.button("🚪 Logout", use_container_width=True, key="nav_logout_btn"):
                for k in ["user_id", "username", "workout_started", "coach_feedback", "audio_to_play"]:
                    st.session_state.pop(k, None)
                st.rerun()


def _render_sidebar(workout_started: bool) -> None:
    """Render sidebar controls for workout configuration and quick stats."""
    with st.sidebar:
        st.markdown("### ⚡ Workout Controls")
        username = st.session_state.get("username", "Athlete")
        st.caption(f"Signed in as **{username}**")
        st.divider()

        st.subheader("Workout Plan")

        if not workout_started:
            plan_exercise = st.selectbox(
                "Exercise",
                options=EXERCISE_OPTIONS,
                key="plan_exercise",
            )
            col_s, col_r = st.columns(2)
            with col_s:
                plan_sets = st.number_input("Sets", min_value=1, max_value=50, key="plan_sets", step=1)
            with col_r:
                plan_reps = st.number_input("Reps / Set", min_value=1, max_value=50, key="plan_reps", step=1)

            st.markdown("")
            if st.button("▶ Start Workout", type="primary", use_container_width=True, key="start_session_button"):
                _start_workout(plan_exercise, plan_sets, plan_reps)
        else:
            exercise = st.session_state.get("exercise_type")
            sets = st.session_state.get("target_sets")
            reps = st.session_state.get("reps_per_set")

            st.info(f"**{exercise}**\n\nTarget: **{sets} Sets × {reps} Reps**")

            if st.button("⏹ End Workout", use_container_width=True, key="end_session_button"):
                _end_workout(exercise)

            st.divider()
            st.subheader("Live Summary")
            st.metric("Total Reps", f"{st.session_state.get('reps', 0)}")
            st.metric("Current Set", f"{st.session_state.get('current_set_reps', 0)} / {reps}")
            st.metric("Sets Completed", f"{st.session_state.get('sets_completed', 0)} / {sets}")


def _render_workout_studio() -> None:
    """Render the active 2-column camera + live metrics workout studio."""
    exercise = st.session_state.get("exercise_type", "Squats")
    total_reps = st.session_state.get("reps", 0)
    current_set_reps = st.session_state.get("current_set_reps", 0)
    reps_per_set = max(1, int(st.session_state.get("reps_per_set", 10) or 1))
    sets_completed = st.session_state.get("sets_completed", 0)
    target_sets = max(1, int(st.session_state.get("target_sets", 3) or 1))

    col_cam, col_stats = st.columns([1.35, 1], gap="large")

    with col_cam:
        with st.container(border=True):
            st.markdown(f"#### 📹 Live Camera — {exercise}")
            context = webrtc_streamer(
                key="exercise-analysis",
                mode=WebRtcMode.SENDRECV,
                video_processor_factory=VideoProcessorClass,
                rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
                media_stream_constraints={"video": True, "audio": False},
                async_processing=True,
            )
            sync_metrics_update(context)
            inject_webrtc_styles()

    with col_stats:
        with st.container(border=True):
            st.markdown("#### 📊 Set & Rep Progress")
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Reps", f"{total_reps}")
            m2.metric("Set Reps", f"{current_set_reps}/{reps_per_set}")
            m3.metric("Sets", f"{sets_completed}/{target_sets}")

            rep_pct = min(1.0, current_set_reps / reps_per_set)
            set_pct = min(1.0, sets_completed / target_sets)

            st.caption(f"Current Set Progress ({int(rep_pct * 100)}%)")
            st.progress(rep_pct)

            st.caption(f"Overall Workout Progress ({int(set_pct * 100)}%)")
            st.progress(set_pct)

        with st.container(border=True):
            st.markdown("#### 📐 Form & Biomechanics")
            _render_exercise_metrics(exercise)

        if st.button("⏹ End Session", use_container_width=True, key="main_end_session_btn"):
            _end_workout(exercise)

    if context.state.playing:
        time.sleep(0.25)
        st.rerun()


@st.dialog("🎯 Exercise Form Guide", width="large")
def _show_full_guide_dialog(exercise: str, img_path: str, guide: dict) -> None:
    """Display the full-size form guide image and tips in a modal dialog."""
    st.subheader(f"{exercise} — Form Guide")
    col_img, col_info = st.columns([1.3, 1], gap="medium")
    with col_img:
        st.image(img_path, use_container_width=True)
    with col_info:
        st.caption(f"**Target Muscles:** {guide.get('focus', '')}")
        st.info(f"📷 **Camera Setup:** {guide.get('camera', '')}")
        st.markdown("**Key Form Tips:**")
        for tip in guide.get("tips", []):
            st.markdown(f"- {tip}")


def _render_pre_workout_dashboard() -> None:
    """Render user-friendly pre-workout setup card and exercise form guide."""
    selected_ex = st.session_state.get("plan_exercise", EXERCISE_OPTIONS[0])
    selected_sets = st.session_state.get("plan_sets", 3)
    selected_reps = st.session_state.get("plan_reps", 10)
    guide = EXERCISE_GUIDE.get(selected_ex, {})

    col_ready, col_guide = st.columns([1.15, 1], gap="large")

    with col_ready:
        st.markdown(
            f"""
            <div class="hero-card">
                <span class="tip-pill">READY TO TRAIN</span>
                <h3 style="margin: 8px 0 4px; color:#FFFFFF;">{selected_ex}</h3>
                <p style="color:#94A3B8; margin-bottom: 18px;">
                    Planned Volume: <strong style="color:#f5a623;">{selected_sets} Sets</strong>
                    &nbsp;×&nbsp;
                    <strong style="color:#f5a623;">{selected_reps} Reps</strong>
                </p>
                <p style="color:#CBD5E1; font-size:0.92rem; margin-bottom: 0;">
                    Adjust your exercise, sets, or reps in the left sidebar anytime, then hit
                    <strong>Start Workout</strong> below to turn on your camera and AI voice coach.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("▶ Start Workout Now", type="primary", use_container_width=True, key="main_start_btn"):
            _start_workout(selected_ex, selected_sets, selected_reps)

    with col_guide:
        img_rel = guide.get("image")
        img_path = Path(img_rel) if img_rel else None
        if guide and img_path and img_path.exists():
            img_b64 = base64.b64encode(img_path.read_bytes()).decode("utf-8")
            tips_html = "".join(f"<li>{tip}</li>" for tip in guide["tips"])
            st.markdown(
                f'<div class="form-guide-card" tabindex="0">'
                f'<img src="data:image/jpeg;base64,{img_b64}" alt="{selected_ex} Form Guide" />'
                f'<div class="form-guide-footer">'
                f'<span class="form-guide-title">🎯 {selected_ex} Form Guide</span>'
                f'<span class="form-guide-hint">Hover / Tap for Tips</span>'
                f"</div>"
                f'<div class="form-guide-overlay">'
                f"<h4>🎯 {selected_ex} Form Guide</h4>"
                f'<p><strong>Target Muscles:</strong> {guide["focus"]}</p>'
                f'<p><strong>📷 Camera Setup:</strong> {guide["camera"]}</p>'
                f'<p style="margin-bottom:4px;"><strong>Key Form Tips:</strong></p>'
                f"<ul>{tips_html}</ul>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button("🔍 View Full Image", use_container_width=True, key="view_full_guide_btn"):
                _show_full_guide_dialog(selected_ex, str(img_path), guide)
        else:
            with st.container(border=True):
                st.markdown(f"#### 🎯 {selected_ex} Form Guide")
                if guide:
                    st.caption(f"**Target Muscles:** {guide['focus']}")
                    st.info(f"📷 **Camera Setup:** {guide['camera']}")
                    st.markdown("**Key Form Tips:**")
                    for tip in guide["tips"]:
                        st.markdown(f"- {tip}")


def _render_workout_history() -> None:
    """Render workout summary KPIs and aggregated history table."""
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


def main():
    load_css(os.path.join(os.getcwd(), "static", "style.css"))
    inject_local_font(os.path.join(os.getcwd(), "static", "AdobeClean.otf"), "AdobeClean")

    init_db()

    if not render_login_wall():
        return

    initial_session_defaults()
    _init_voice_pipeline()

    workout_started = st.session_state.get("workout_started", False)

    _render_sidebar(workout_started)
    _render_header()

    if st.session_state.get("audio_to_play"):
        autoplay_audio(st.session_state.audio_to_play)

    if st.session_state.get("coach_feedback"):
        st.markdown(
            f'<div class="coach-banner">🤖 <strong>AI Coach:</strong> {st.session_state.coach_feedback}</div>',
            unsafe_allow_html=True,
        )

    if workout_started:
        _render_workout_studio()
        st.divider()
        with st.expander("📅 View Workout History", expanded=False):
            _render_workout_history()
    else:
        tab_setup, tab_history = st.tabs(["🏋️ Workout Setup", "📊 Workout History"])
        with tab_setup:
            _render_pre_workout_dashboard()
        with tab_history:
            _render_workout_history()


if __name__ == "__main__":
    page = st.query_params.get("page", "home")

    if page == "home":
        show_landing()
    else:
        main()
