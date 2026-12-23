import logging
import time
import streamlit as st

logger = logging.getLogger(__name__)


class VoicePipeline:
    def __init__(self, llm, tts):
        self.llm = llm
        self.tts = tts
        self.last_spoken_at = 0

    def _find_form_issue(self, exercise, metrics):
        if "issue" in metrics:
            return metrics["issue"]

        bad_signals = []
        if exercise == "Squats":
            if metrics.get("depth_status") == "TOO HIGH":
                bad_signals.append(f"depth_status=TOO HIGH, knee_angle={metrics.get('knee_angle')}°")
            back_angle = metrics.get("back_angle", 180)
            if isinstance(back_angle, (int, float)) and back_angle < 130:
                bad_signals.append(f"back_angle={int(back_angle)}° (<130° forward lean)")
        elif exercise == "Push-ups":
            if metrics.get("body_alignment") == "Poor Form":
                bad_signals.append(f"body_alignment=Poor Form, elbow_angle={metrics.get('elbow_angle')}°")
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_signals.append(f"hip_status={metrics.get('hip_status')}")
        elif exercise == "Biceps Curls (Dumbbell)":
            if metrics.get("swing_status") == "SWINGING":
                bad_signals.append(f"swing_status=SWINGING, elbow_angle={metrics.get('elbow_angle')}°")
            if metrics.get("shoulder_status") == "ELBOW DRIFTING":
                bad_signals.append(f"shoulder_status=ELBOW DRIFTING, elbow_angle={metrics.get('elbow_angle')}°")
        elif exercise == "Shoulder Press":
            if metrics.get("back_arch_status") in ("Excessive Arch", "Slight Arch"):
                bad_signals.append(f"back_arch_status={metrics.get('back_arch_status')}, elbow_angle={metrics.get('elbow_angle')}°")
        elif exercise == "Lunges":
            if metrics.get("balance_status") == "OFF BALANCE":
                bad_signals.append(f"balance_status=OFF BALANCE, front_knee_angle={metrics.get('front_knee_angle')}°, torso_angle={metrics.get('torso_angle')}°")
        elif exercise == "Jumping Jacks":
            if metrics.get("jack_form") in ("ARMS LOW", "FEET NARROW"):
                bad_signals.append(f"jack_form={metrics.get('jack_form')}, arm_angle={metrics.get('arm_angle')}°, stance_ratio={metrics.get('stance_ratio')}")
        elif exercise == "Pull-ups / Chin-ups":
            if metrics.get("kip_status") == "KIPPING":
                bad_signals.append(f"kip_status=KIPPING, elbow_angle={metrics.get('elbow_angle')}°")
        elif exercise == "Tricep Dips":
            if metrics.get("lean_status") == "EXCESSIVE LEAN":
                bad_signals.append(f"lean_status=EXCESSIVE LEAN, elbow_angle={metrics.get('elbow_angle')}°")
        elif exercise == "Plank Hold":
            if metrics.get("body_alignment") == "Poor Form":
                bad_signals.append("body_alignment=Poor Form")
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_signals.append(f"hip_status={metrics.get('hip_status')}")
        elif exercise == "Mountain Climbers":
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_signals.append(f"hip_status={metrics.get('hip_status')}, knee_drive_angle={metrics.get('knee_drive_angle')}°")

        if not bad_signals:
            return None

        return "; ".join(bad_signals)

    def process_event(self, event, exercise, metrics):
        issue = self._find_form_issue(exercise, metrics)

        now = time.time()

        is_silent_milestone = event in ["workout_started", "set_completed", "workout_completed"]
        is_inactivity = event in ["no_pose_detected", "no_exercise_performed"]

        if not is_silent_milestone:
            if not issue:
                return None

            if now - self.last_spoken_at < 5:
                return None

        try:
            text = self.llm.give_feedback(event, issue, exercise=exercise, metrics=metrics)
        except Exception as exc:
            logger.warning("Groq LLM feedback failed (%s): %s", type(exc).__name__, exc)
            if not issue:
                return None
            text = f"{exercise}: {issue}"

        voice = None
        if not is_silent_milestone and (is_inactivity or issue):
            try:
                voice = self.tts.speak(text)
            except Exception as exc:
                logger.warning("TTS synthesis failed (%s): %s", type(exc).__name__, exc)
                voice = None

        if not is_silent_milestone:
            self.last_spoken_at = now

        return voice, text
    

def autoplay_audio(audio_bytes):
    if not audio_bytes:
        return
    
    st.markdown("<style>[data-testid='stAudio'] {display: none;}</style>", unsafe_allow_html=True)
    
    st.audio(audio_bytes, format="audio/mp3", autoplay=True)