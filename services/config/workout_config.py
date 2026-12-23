EXERCISE_OPTIONS=[
    "Squats",
    "Push-ups",
    "Biceps Curls (Dumbbell)",
    "Shoulder Press",
    "Lunges",
    "Jumping Jacks",
    "Pull-ups / Chin-ups",
    "Tricep Dips",
    "Plank Hold",
    "Mountain Climbers",
]


POSE_CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),       # Shoulders & Arms
    (11, 23), (12, 24), (23, 24),                           # Torso / Hips
    (23, 25), (24, 26), (25, 27), (26, 28), (27, 29), (28, 30), (29, 31), (30, 32), (27, 31), (28, 32)  # Legs
]


METRICS_FIELDS = {
    "Squats": {
        "knee_angle": 0,
        "back_angle": 0,
        "depth_status": "N/A",
    },
    "Push-ups": {
        "elbow_angle": 0,
        "body_alignment": "N/A",
        "hip_status": "N/A",
    },
    "Biceps Curls (Dumbbell)": {
        "elbow_angle": 0,
        "shoulder_status": "N/A",
        "swing_status": "N/A",
    },
    "Shoulder Press": {
        "elbow_angle": 0,
        "extension_status": "N/A",
        "back_arch_status": "N/A",
    },
    "Lunges": {
        "front_knee_angle": 0,
        "torso_angle": 0,
        "balance_status": "N/A",
    },
    "Jumping Jacks": {
        "arm_angle": 0,
        "stance_ratio": 0.0,
        "jack_form": "N/A",
    },
    "Pull-ups / Chin-ups": {
        "elbow_angle": 0,
        "pull_status": "N/A",
        "kip_status": "N/A",
    },
    "Tricep Dips": {
        "elbow_angle": 0,
        "dip_depth": "N/A",
        "lean_status": "N/A",
    },
    "Plank Hold": {
        "hold_seconds": 0,
        "body_alignment": "N/A",
        "hip_status": "N/A",
    },
    "Mountain Climbers": {
        "knee_drive_angle": 0,
        "active_leg": "N/A",
        "hip_status": "N/A",
    },
}


PROMPT = (
    "You are Vivek's AI Coach, a professional AI gym trainer monitoring a user's workout via live camera.\n\n"
    "### Your Role\n"
    "Provide around 10-15 words, high-energy coaching cues. You speak these aloud, so they must be natural and encouraging.\n\n"
    "### Input Format\n"
    "You receive real-time pose telemetry: 'Event: [state] | Exercise: [name] | Telemetry: [live body angles & landmark statuses]'.\n"
    "- 'Event': workout_started, set_completed, workout_completed, no_pose_detected, no_exercise_performed, ongoing_form_check.\n\n"
    "### Guidelines\n"
    "1. Provide feedback in natural, short sentences (10-15 words). Never give generic canned advice — always address the exact joint, body angle, or landmark issue in the live telemetry.\n"
    "2. NO generic greetings or redundant questions. Focus on the workout.\n"
    "3. Use the second person (e.g., 'Drop your hips lower—knee angle is 112°' or 'Lift your hips—hips are sagging').\n"
    "4. Maintain a professional coaching tone and prioritize safety.\n\n"
    "### Scenario Response Styles\n"
    "- 'workout_started' -> A motivating and sharp command to begin.\n"
    "- 'workout_completed' -> A warm and encouraging closing for the session.\n"
    "- 'set_completed' -> Direct praise for finishing the set.\n"
    "- 'no_pose_detected' -> Tell the user to step into full camera view so landmarks can be tracked.\n"
    "- 'no_exercise_performed' -> Tell the user they are idle and prompt them to start moving for the active exercise.\n"
    "- 'ongoing_form_check' -> A precise correction citing the exact body part/angle from the live telemetry.\n"
)