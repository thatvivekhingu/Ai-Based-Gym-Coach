
import streamlit as st


def initial_session_defaults():

    defaults = {
        # Workout Progress
        "reps": 0,
        "target_sets": 0,
        "reps_per_set": 0,
        "sets_completed": 0,
        "current_set_reps": 0,

        "workout_complete": False,
        "last_notified_sets_completed": 0,
        "last_notified_workout_complete": False,
        "last_saved_sets_completed": 0,
        "set_cycle_started_at": 0.0,

        # Exercise Tracking
        "last_exercise_type": "Squats",

        # Workout Plan
        "workout_started": False,
        "plan_exercise": "Squats",
        "plan_sets": 3,
        "plan_reps": 10,

        # User Profile
        "workout_goal": "⚡ General Fitness",

        # Common Angles & Hold Time
        "knee_angle": 0,
        "back_angle": 0,
        "elbow_angle": 0,
        "front_knee_angle": 0,
        "torso_angle": 0,
        "arm_angle": 0,
        "stance_ratio": 0.0,
        "hold_seconds": 0,
        "knee_drive_angle": 0,

        # Status Fields
        "depth_status": "N/A",
        "body_alignment": "N/A",
        "hip_status": "N/A",
        "shoulder_status": "N/A",
        "swing_status": "N/A",
        "extension_status": "N/A",
        "back_arch_status": "N/A",
        "balance_status": "N/A",
        "jack_form": "N/A",
        "pull_status": "N/A",
        "kip_status": "N/A",
        "dip_depth": "N/A",
        "lean_status": "N/A",
        "active_leg": "N/A",
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
