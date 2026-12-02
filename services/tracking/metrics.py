import streamlit as st


def sync_metrics_update(context) -> None:
    """
    Synchronizes real-time workout metrics from the WebRTC video processor 
    to Streamlit session_state so the UI and sidebar update dynamically.
    """
    if not context or not context.video_processor:
        return

    processor = context.video_processor

    metric_fields = [
        "reps",
        "current_set_reps",
        "sets_completed",
        "knee_angle",
        "back_angle",
        "elbow_angle",
        "front_knee_angle",
        "torso_angle",
        "depth_status",
        "body_alignment",
        "hip_status",
        "shoulder_status",
        "swing_status",
        "extension_status",
        "back_arch_status",
        "balance_status",
        "workout_complete",
    ]

    for field in metric_fields:
        if hasattr(processor, field):
            value = getattr(processor, field)
            if value is not None:
                st.session_state[field] = value

