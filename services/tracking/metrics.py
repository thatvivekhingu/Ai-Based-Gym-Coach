import streamlit as st
import time
from services.config.workout_config import METRICS_FIELDS
from services.persistence.exercise_repository import add_exercise


def sync_metrics_update(context):
    if not context or not hasattr(context, "state") or not context.state.playing:
        return
    
    processor = getattr(context, "video_processor", None)

    if not processor:
        return 
    
    exercise = st.session_state.get("exercise_type")

    if not exercise:
        return
    
    processor.set_exercise(exercise)
    latest_metrics = processor.get_latest_metrics()

    if not latest_metrics:
        return
    
    reps = latest_metrics.get("reps", 0)

    if reps is None:
        reps = 0
        
    st.session_state.reps = reps

    fields = METRICS_FIELDS.get(exercise)

    if not fields:
        return 

    for key, default in fields.items():
        st.session_state[key] = latest_metrics.get(key, default)

    reps_per_set = st.session_state.get("reps_per_set", 0)
    target_sets = st.session_state.get("target_sets", 0)

    if reps is not None and reps_per_set > 0 and target_sets > 0:
        sets_completed = reps // reps_per_set
        current_set_reps = reps % reps_per_set
        workout_completed = sets_completed >= target_sets 
    else:
        sets_completed = 0
        current_set_reps = 0
        workout_completed = False

    st.session_state.sets_completed = sets_completed
    st.session_state.current_set_reps = current_set_reps
    st.session_state.workout_completed = workout_completed

    last_saved_sets = st.session_state.get("last_saved_sets_completed", 0)

    if target_sets > 0 and reps_per_set > 0 and sets_completed > last_saved_sets:
        newly_completed = sets_completed - last_saved_sets
        now_ts = time.time()
        started_at = st.session_state.get("set_cycle_started_at", now_ts)
        time_taken = now_ts - started_at
        user_id = st.session_state.get("user_id", 0)

        add_exercise(user_id, exercise, newly_completed * reps_per_set, newly_completed, time_taken)

        if st.session_state.get("voice_pipeline"):
            result = st.session_state.voice_pipeline.process_event(
                event="set_completed",
                exercise=exercise,
                metrics=latest_metrics,
            )

            if result:
                st.session_state.audio_to_play, st.session_state.coach_feedback = result

        st.session_state.set_cycle_started_at = now_ts
        st.session_state.last_saved_sets_completed = sets_completed

    if workout_completed and not st.session_state.get("last_notified_workout_complete", False):
        st.session_state.last_notified_workout_complete = True

        if st.session_state.get("voice_pipeline"):
            result = st.session_state.voice_pipeline.process_event(
                event="workout_completed",
                exercise=exercise,
                metrics=latest_metrics,
            )

            if result:
                st.session_state.audio_to_play, st.session_state.coach_feedback = result
                
    now_ts = time.time()
    if st.session_state.get("_activity_exercise") != exercise:
        st.session_state._activity_exercise = exercise
        st.session_state._last_activity_reps = reps
        st.session_state._last_activity_at = now_ts
    elif reps != st.session_state.get("_last_activity_reps", 0):
        st.session_state._last_activity_reps = reps
        st.session_state._last_activity_at = now_ts

    pose_detected = latest_metrics.get("pose_detected", True)
    pipeline = st.session_state.get("voice_pipeline")

    if not pose_detected:
        telemetry = "pose_detected=False (no landmarks visible)"
        st.session_state.active_form_issue = telemetry
        if pipeline:
            result = pipeline.process_event(
                event="no_pose_detected",
                exercise=exercise,
                metrics={**latest_metrics, "issue": telemetry},
            )
            if result:
                st.session_state.audio_to_play, feedback_text = result
                st.session_state.coach_feedback = feedback_text
                st.session_state.active_form_issue = f"{feedback_text} ({telemetry})"
        return

    if pipeline:
        form_issue = pipeline._find_form_issue(exercise, latest_metrics)
        st.session_state.active_form_issue = form_issue

        if form_issue:
            result = pipeline.process_event(
                event="ongoing_form_check",
                exercise=exercise,
                metrics=latest_metrics,
            )
            if result:
                st.session_state.audio_to_play, feedback_text = result
                st.session_state.coach_feedback = feedback_text
                st.session_state.active_form_issue = f"{feedback_text} ({form_issue})"
                st.session_state._last_activity_at = now_ts
        elif now_ts - st.session_state.get("_last_activity_at", now_ts) >= 10:
            idle_sec = int(now_ts - st.session_state.get("_last_activity_at", now_ts))
            live_angles = ", ".join(
                f"{k}={latest_metrics.get(k)}" for k in fields.keys()
            )
            idle_telemetry = f"idle_seconds={idle_sec}s, reps={reps}, {live_angles}"
            st.session_state.active_form_issue = idle_telemetry
            result = pipeline.process_event(
                event="no_exercise_performed",
                exercise=exercise,
                metrics={**latest_metrics, "issue": idle_telemetry},
            )
            if result:
                st.session_state.audio_to_play, feedback_text = result
                st.session_state.coach_feedback = feedback_text
                st.session_state.active_form_issue = f"{feedback_text} ({idle_telemetry})"
                st.session_state._last_activity_at = now_ts