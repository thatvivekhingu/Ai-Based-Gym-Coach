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

        if exercise == "Squats":
            depth = metrics.get("depth_status", "")
            back_angle = metrics.get("back_angle", 180)
            knee_angle = metrics.get("knee_angle")

            if depth == "TOO HIGH":
                angle_txt = f" (knee angle {int(knee_angle)}°)" if isinstance(knee_angle, (int, float)) else ""
                return f"Knees / Squat Depth{angle_txt}: Squat is too shallow — bend your knees and drop your hips lower."

            if isinstance(back_angle, (int, float)) and back_angle < 130:
                return f"Lower Back Posture (back angle {int(back_angle)}°): Leaning too far forward — keep your chest lifted."

        elif exercise == "Push-ups":
            alignment = metrics.get("body_alignment", "")
            hip_status = metrics.get("hip_status", "")
            
            if alignment == "Poor Form":
                return "The user's body is not straight during the push-up."

            if hip_status == "SAGGING":
                return "The user's hips are sagging down during the push-up."

            if hip_status == "PIKED UP":
                return "The user's hips are too high — lower them to form a straight line."

        elif exercise == "Biceps Curls (Dumbbell)":
            swing = metrics.get("swing_status", "")
            shoulder = metrics.get("shoulder_status", "")
            
            if swing == "SWINGING":
                return "The user is swinging their torso during the curl — keep the body still."

            if shoulder == "ELBOW DRIFTING":
                return "The user's elbow is drifting away from their side during the curl."

        elif exercise == "Shoulder Press":
            back_arch = metrics.get("back_arch_status", "")
            extension = metrics.get("extension_status", "")
            
            if back_arch == "Excessive Arch":
                return "The user is arching their lower back excessively during the press."

            if back_arch == "Slight Arch":
                return "Slight back arch detected — encourage the user to brace their core."

        elif exercise == "Lunges":
            balance = metrics.get("balance_status", "")
            
            if balance == "OFF BALANCE":
                return "The user is losing balance during the lunge — feet should be hip-width apart."

        elif exercise == "Jumping Jacks":
            jack_form = metrics.get("jack_form", "")
            if jack_form == "ARMS LOW":
                return "Raise both arms higher overhead on each jumping jack."
            if jack_form == "FEET NARROW":
                return "Jump your feet wider apart to match your overhead arm raise."

        elif exercise == "Pull-ups / Chin-ups":
            if metrics.get("kip_status") == "KIPPING":
                return "Control your legs and avoid kipping or swinging during the pull-up."

        elif exercise == "Tricep Dips":
            if metrics.get("lean_status") == "EXCESSIVE LEAN":
                return "Keep your torso more upright and avoid excessive forward lean during dips."

        elif exercise == "Plank Hold":
            if metrics.get("body_alignment") == "Poor Form":
                return "Straighten your body into a rigid plank line from shoulders to ankles."
            if metrics.get("hip_status") == "SAGGING":
                return "Brace your core and lift your sagging hips during the plank."
            if metrics.get("hip_status") == "PIKED UP":
                return "Lower your hips slightly so your body forms a straight line."

        elif exercise == "Mountain Climbers":
            if metrics.get("hip_status") == "SAGGING":
                return "Keep your core tight and stop your hips from sagging during mountain climbers."
            if metrics.get("hip_status") == "PIKED UP":
                return "Lower your hips to stay in a flat plank while driving your knees."

        return None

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
            text = self.llm.give_feedback(event, issue)
        except Exception as exc:
            logger.warning("Groq LLM feedback failed (%s): %s", type(exc).__name__, exc)
            if not issue:
                return None
            text = issue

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