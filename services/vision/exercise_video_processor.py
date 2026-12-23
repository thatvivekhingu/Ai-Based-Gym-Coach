import os
import time
import cv2
import av
import numpy as np
import mediapipe as mp
import threading
from streamlit_webrtc import VideoProcessorBase
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from detectors.squat import SquatDetector
from detectors.pushup import PushUpDetector
from detectors.biceps_curl import BicepsCurlDetector
from detectors.shoulder_press import ShoulderPressDetector
from detectors.lunges import LungesDetector
from detectors.jumping_jacks import JumpingJacksDetector
from detectors.pullups import PullUpsDetector
from detectors.tricep_dips import TricepDipsDetector
from detectors.plank_hold import PlankHoldDetector
from detectors.mountain_climbers import MountainClimbersDetector
from services.config.workout_config import POSE_CONNECTIONS


class VideoProcessorClass(VideoProcessorBase):
    def __init__(self):
        self._lock = threading.Lock()
        self._latest_metrics = None
        self._exercise_type = "Squats"

        model_path = os.path.join(os.getcwd(), "ml_models", "pose_landmarker_full.task")
        base_option = python.BaseOptions(model_asset_path=model_path)

        options = vision.PoseLandmarkerOptions(
            base_options=base_option,
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=0.7,
            min_pose_presence_confidence=0.7,
            min_tracking_confidence=0.7,
            output_segmentation_masks=False
        )

        self._landmarker = vision.PoseLandmarker.create_from_options(options)

        self._detectors = {
            "Squats": SquatDetector(),
            "Push-ups": PushUpDetector(),
            "Biceps Curls (Dumbbell)": BicepsCurlDetector(),
            "Shoulder Press": ShoulderPressDetector(),
            "Lunges": LungesDetector(),
            "Jumping Jacks": JumpingJacksDetector(),
            "Pull-ups / Chin-ups": PullUpsDetector(),
            "Tricep Dips": TricepDipsDetector(),
            "Plank Hold": PlankHoldDetector(),
            "Mountain Climbers": MountainClimbersDetector(),
        }

        self._frame_timestamps_ms = 0
        self._ema_state = {}
        self._rep_tracker = {}

    def _ema(self, key: str, value: float, alpha: float = 0.4) -> int:
        """Apply exponential moving average to smooth single-frame MediaPipe angle jitter."""
        if not hasattr(self, "_ema_state"):
            self._ema_state = {}
        prev = self._ema_state.get(key)
        smoothed = float(value) if prev is None else (alpha * float(value) + (1.0 - alpha) * prev)
        self._ema_state[key] = smoothed
        return int(round(smoothed))

    def _smooth_metrics(self, metrics: dict, ex_type: str) -> None:
        """Smooth angle metrics in-place using EMA."""
        for key in ("knee_angle", "back_angle", "elbow_angle", "front_knee_angle", "torso_angle", "arm_angle", "knee_drive_angle"):
            if key in metrics and isinstance(metrics[key], (int, float)) and metrics[key] > 0:
                metrics[key] = self._ema(f"{ex_type}:{key}", metrics[key])

    def _compute_bilateral_angles(self, landmarks, triplets, ex_type: str):
        """Return list of (a_idx, b_idx, c_idx, smoothed_deg) for visible sides."""
        out = []
        for side_idx, (a_idx, b_idx, c_idx) in enumerate(triplets):
            pa, pb, pc = landmarks[a_idx], landmarks[b_idx], landmarks[c_idx]
            if pa.visibility <= 0.6 or pb.visibility <= 0.6 or pc.visibility <= 0.6:
                continue
            ang1 = np.degrees(np.arctan2(pa.y - pb.y, pa.x - pb.x))
            ang2 = np.degrees(np.arctan2(pc.y - pb.y, pc.x - pb.x))
            diff = (ang2 - ang1 + 360) % 360
            raw_deg = (360 - diff) if diff > 180 else diff
            deg = self._ema(f"{ex_type}:side{side_idx}:{b_idx}", raw_deg)
            out.append((a_idx, b_idx, c_idx, deg))
        return out

    def _update_rep_quality(self, ex_type: str, metrics: dict, has_form_issue: bool):
        """Track Clean Reps vs Form-Break Reps and detect too-fast rep tempo (<0.8s)."""
        if not hasattr(self, "_rep_tracker"):
            self._rep_tracker = {}
        state = self._rep_tracker.setdefault(
            ex_type,
            {"last_reps": 0, "last_rep_ts": None, "tempo_warn_until": 0.0, "clean_reps": 0, "bad_reps": 0, "had_break": False},
        )
        now = time.time()
        reps = int(metrics.get("reps", 0) or 0)

        if reps < state["last_reps"]:
            state["last_reps"] = reps
            state["clean_reps"] = 0
            state["bad_reps"] = 0
            state["had_break"] = False
            state["last_rep_ts"] = None
            state["tempo_warn_until"] = 0.0

        if has_form_issue:
            state["had_break"] = True

        if reps > state["last_reps"] and ex_type != "Plank Hold":
            delta_reps = reps - state["last_reps"]
            if state["last_rep_ts"] is not None:
                dt = now - state["last_rep_ts"]
                if 0.15 < dt < 0.8:
                    state["tempo_warn_until"] = now + 2.0
                    state["had_break"] = True
            state["last_rep_ts"] = now
            if state["had_break"]:
                state["bad_reps"] += delta_reps
            else:
                state["clean_reps"] += delta_reps
            state["had_break"] = False
            state["last_reps"] = reps

        tempo_bad = ex_type != "Plank Hold" and now < state["tempo_warn_until"]
        metrics["clean_reps"] = state["clean_reps"] if ex_type != "Plank Hold" else reps
        metrics["bad_reps"] = state["bad_reps"] if ex_type != "Plank Hold" else 0
        metrics["tempo_status"] = "TOO FAST" if tempo_bad else "CONTROLLED"
        return tempo_bad
    
    def set_latest_metrics(self, metrics):
        with self._lock:
            self._latest_metrics = metrics.copy()

    def get_latest_metrics(self):
        with self._lock:
            return None if self._latest_metrics is None else self._latest_metrics.copy()
        
    def set_exercise(self, exercise_type):
        with self._lock:
            self._exercise_type = exercise_type

    def get_exercise(self):
        with self._lock:
            return self._exercise_type
        
    def _evaluate_form(self, metrics, ex_type):
        """Return (form_score_pct, bad_joint_indices, bad_landmark_tags, bilateral_triplets, status_line)."""
        bad_joints = set()
        bad_tags = []  # list of (landmark_idx, label, detail)
        score = 100
        triplets = [(23, 25, 27), (24, 26, 28)]
        status_line = "FORM: OPTIMAL"

        if ex_type == "Squats":
            triplets = [(23, 25, 27), (24, 26, 28)]
            if metrics.get("depth_status") == "TOO HIGH":
                bad_joints.update((25, 26))
                bad_tags.append((25, "KNEE", f"Knee {metrics.get('knee_angle', 0)}deg — TOO HIGH"))
                score -= 30
            if isinstance(metrics.get("back_angle"), (int, float)) and metrics["back_angle"] < 130:
                bad_joints.update((11, 12, 23, 24))
                bad_tags.append((23, "BACK/HIP", f"Back {int(metrics['back_angle'])}deg — FORWARD LEAN"))
                score -= 25
            status_line = f"KNEE {metrics.get('knee_angle', 0)}deg | {metrics.get('depth_status', 'N/A')}"
        elif ex_type == "Push-ups":
            triplets = [(11, 13, 15), (12, 14, 16)]
            if metrics.get("body_alignment") == "Poor Form":
                bad_joints.update((23, 24))
                bad_tags.append((23, "TORSO", "Body alignment — POOR FORM"))
                score -= 25
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_joints.update((23, 24))
                bad_tags.append((24, "HIP", f"Hips — {metrics.get('hip_status')}"))
                score -= 30
            status_line = f"ELBOW {metrics.get('elbow_angle', 0)}deg | HIP {metrics.get('hip_status', 'N/A')}"
        elif ex_type == "Biceps Curls (Dumbbell)":
            triplets = [(11, 13, 15), (12, 14, 16)]
            if metrics.get("swing_status") == "SWINGING":
                bad_joints.update((11, 12, 23, 24))
                bad_tags.append((23, "TORSO", "Torso — SWINGING"))
                score -= 30
            if metrics.get("shoulder_status") == "ELBOW DRIFTING":
                bad_joints.update((13, 14))
                bad_tags.append((13, "ELBOW", "Elbow — DRIFTING"))
                score -= 25
            status_line = f"ELBOW {metrics.get('elbow_angle', 0)}deg | {metrics.get('swing_status', 'N/A')}"
        elif ex_type == "Shoulder Press":
            triplets = [(11, 13, 15), (12, 14, 16)]
            arch = metrics.get("back_arch_status", "")
            if arch == "Excessive Arch":
                bad_joints.update((23, 24))
                bad_tags.append((23, "LOWER BACK", "Lower Back — EXCESSIVE ARCH"))
                score -= 35
            elif arch == "Slight Arch":
                bad_joints.update((23, 24))
                bad_tags.append((23, "LOWER BACK", "Lower Back — SLIGHT ARCH"))
                score -= 15
            status_line = f"ELBOW {metrics.get('elbow_angle', 0)}deg | {metrics.get('extension_status', 'N/A')}"
        elif ex_type == "Lunges":
            triplets = [(23, 25, 27), (24, 26, 28)]
            if metrics.get("balance_status") == "OFF BALANCE":
                bad_joints.update((25, 26))
                bad_tags.append((25, "FRONT KNEE", f"Knee {metrics.get('front_knee_angle', 0)}deg — OFF BALANCE"))
                score -= 35
            status_line = f"KNEE {metrics.get('front_knee_angle', 0)}deg | {metrics.get('balance_status', 'N/A')}"
        elif ex_type == "Jumping Jacks":
            triplets = [(23, 11, 15), (24, 12, 16)]
            if metrics.get("jack_form") in ("ARMS LOW", "FEET NARROW"):
                bad_joints.update((11, 12, 15, 16))
                bad_tags.append((15, "ARMS/STANCE", f"Form — {metrics.get('jack_form')}"))
                score -= 25
            status_line = f"ARM {metrics.get('arm_angle', 0)}deg | {metrics.get('jack_form', 'N/A')}"
        elif ex_type == "Pull-ups / Chin-ups":
            triplets = [(11, 13, 15), (12, 14, 16)]
            if metrics.get("kip_status") == "KIPPING":
                bad_joints.update((23, 24, 27, 28))
                bad_tags.append((23, "HIP/LEGS", "Legs — KIPPING"))
                score -= 30
            status_line = f"ELBOW {metrics.get('elbow_angle', 0)}deg | {metrics.get('kip_status', 'N/A')}"
        elif ex_type == "Tricep Dips":
            triplets = [(11, 13, 15), (12, 14, 16)]
            if metrics.get("lean_status") == "EXCESSIVE LEAN":
                bad_joints.update((11, 12))
                bad_tags.append((11, "SHOULDER/TORSO", "Torso — EXCESSIVE LEAN"))
                score -= 30
            status_line = f"ELBOW {metrics.get('elbow_angle', 0)}deg | {metrics.get('dip_depth', 'N/A')}"
        elif ex_type == "Plank Hold":
            triplets = [(11, 23, 27), (12, 24, 28)]
            if metrics.get("body_alignment") == "Poor Form":
                bad_joints.update((23, 24))
                bad_tags.append((23, "TORSO", "Body — POOR ALIGNMENT"))
                score -= 25
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_joints.update((23, 24))
                bad_tags.append((24, "HIP", f"Hips — {metrics.get('hip_status')}"))
                score -= 35
            status_line = f"HOLD {metrics.get('hold_seconds', 0)}s | HIP {metrics.get('hip_status', 'N/A')}"
        elif ex_type == "Mountain Climbers":
            triplets = [(23, 25, 27), (24, 26, 28)]
            if metrics.get("hip_status") in ("SAGGING", "PIKED UP"):
                bad_joints.update((23, 24))
                bad_tags.append((24, "HIP", f"Hips — {metrics.get('hip_status')}"))
                score -= 30
            status_line = f"LEG {metrics.get('active_leg', 'N/A')} | HIP {metrics.get('hip_status', 'N/A')}"

        return max(25, min(100, score)), bad_joints, bad_tags, triplets, status_line

    def _draw_joint_arcs(self, img, landmarks, triplets, bad_joints):
        """Draw translucent angle arcs and live degree labels on both Left and Right tracked joints."""
        h, w = img.shape[:2]
        bad_joints = bad_joints or set()
        visible_arcs = []

        for a_idx, b_idx, c_idx in triplets:
            pa, pb, pc = landmarks[a_idx], landmarks[b_idx], landmarks[c_idx]
            if pa.visibility <= 0.6 or pb.visibility <= 0.6 or pc.visibility <= 0.6:
                continue

            ax, ay = int(pa.x * w), int(pa.y * h)
            bx, by = int(pb.x * w), int(pb.y * h)
            cx, cy = int(pc.x * w), int(pc.y * h)

            ang1 = np.degrees(np.arctan2(ay - by, ax - bx))
            ang2 = np.degrees(np.arctan2(cy - by, cx - bx))
            diff = (ang2 - ang1 + 360) % 360
            if diff > 180:
                ang1, ang2 = ang2, ang1 + 360
                interior_deg = int(round(360 - diff))
            else:
                interior_deg = int(round(diff))

            is_side_bad = (a_idx in bad_joints) or (b_idx in bad_joints) or (c_idx in bad_joints)
            arc_color = (45, 165, 255) if is_side_bad else (90, 230, 140)
            visible_arcs.append((bx, by, ang1, ang2, interior_deg, arc_color))

        if not visible_arcs:
            return

        for bx, by, ang1, ang2, _, arc_color in visible_arcs:
            x1, y1 = max(0, bx - 36), max(0, by - 36)
            x2, y2 = min(w, bx + 37), min(h, by + 37)
            if x2 > x1 and y2 > y1:
                roi = img[y1:y2, x1:x2]
                roi_overlay = roi.copy()
                cv2.ellipse(roi_overlay, (bx - x1, by - y1), (34, 34), 0, ang1, ang2, arc_color, -1, cv2.LINE_AA)
                cv2.addWeighted(roi_overlay, 0.24, roi, 0.76, 0, roi)

        for bx, by, ang1, ang2, interior_deg, arc_color in visible_arcs:
            cv2.ellipse(img, (bx, by), (34, 34), 0, ang1, ang2, arc_color, 3, cv2.LINE_AA)
            label_x = max(10, min(w - 75, bx + 14))
            label_y = max(24, min(h - 14, by - 14))
            cv2.putText(
                img,
                f"{interior_deg}deg",
                (label_x, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                arc_color,
                2,
                cv2.LINE_AA,
            )

    def _draw_skeleton(self, img, landmarks, bad_joints=None):
        h, w = img.shape[:2]
        bad_joints = bad_joints or set()

        for start_idx, end_idx in POSE_CONNECTIONS:
            p1 = landmarks[start_idx]
            p2 = landmarks[end_idx]

            if p1.visibility > 0.7 and p2.visibility > 0.7:
                is_seg_bad = start_idx in bad_joints or end_idx in bad_joints
                seg_color = (45, 150, 255) if is_seg_bad else (90, 225, 130)
                cv2.line(
                    img,
                    (int(p1.x * w), int(p1.y * h)),
                    (int(p2.x * w), int(p2.y * h)),
                    seg_color,
                    5,
                    cv2.LINE_AA,
                )

        for idx, lm in enumerate(landmarks):
            if lm.visibility > 0.7:
                pt = (int(lm.x * w), int(lm.y * h))
                if idx in bad_joints:
                    cv2.circle(img, pt, 13, (40, 120, 255), 2, cv2.LINE_AA)
                    cv2.circle(img, pt, 7, (50, 70, 255), -1, cv2.LINE_AA)
                else:
                    cv2.circle(img, pt, 6, (255, 210, 60), -1, cv2.LINE_AA)

    def _draw_pro_hud(self, img, ex_type, metrics, form_score, status_line):
        """Draw a translucent top-left HUD card with reps and a live form-score bar."""
        reps = int(metrics.get("reps", 0) or 0)
        box_w, box_h = 315, 92
        x0, y0 = 16, 16

        h, w = img.shape[:2]
        x1, y1 = max(0, x0), max(0, y0)
        x2, y2 = min(w, x0 + box_w), min(h, y0 + box_h)
        if x2 > x1 and y2 > y1:
            roi = img[y1:y2, x1:x2]
            roi_overlay = np.full_like(roi, (14, 14, 18))
            cv2.addWeighted(roi_overlay, 0.72, roi, 0.28, 0, roi)

        bar_color = (90, 225, 130) if form_score >= 80 else ((45, 175, 255) if form_score >= 55 else (60, 60, 255))
        cv2.rectangle(img, (x0, y0), (x0 + box_w, y0 + box_h), bar_color, 1, cv2.LINE_AA)

        cv2.putText(img, ex_type.upper()[:22], (x0 + 12, y0 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 235, 240), 1, cv2.LINE_AA)
        cv2.putText(img, f"REPS: {reps}   FORM: {form_score}%", (x0 + 12, y0 + 48), cv2.FONT_HERSHEY_SIMPLEX, 0.58, bar_color, 2, cv2.LINE_AA)

        # Form gauge bar
        bar_x, bar_y, bar_w, bar_h = x0 + 12, y0 + 58, box_w - 24, 8
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (55, 55, 65), -1)
        fill_w = max(4, int(bar_w * (form_score / 100.0)))
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), bar_color, -1)

        cv2.putText(img, status_line[:34], (x0 + 12, y0 + 83), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (195, 200, 210), 1, cv2.LINE_AA)

    def _draw_visual_landmark_alerts(self, img, landmarks, bad_tags):
        """Draw silent visual alert border, landmark callout tags, and bottom alert bar for headphone users."""
        if not bad_tags:
            return
        h, w = img.shape[:2]

        # 1. High-contrast amber-red border around the camera frame
        cv2.rectangle(img, (3, 3), (w - 4, h - 4), (45, 95, 255), 6, cv2.LINE_AA)

        # 2. Direct callout tag next to each wrong landmark on the body
        for lm_idx, short_label, _ in bad_tags:
            if 0 <= lm_idx < len(landmarks) and landmarks[lm_idx].visibility > 0.6:
                px = max(12, min(w - 130, int(landmarks[lm_idx].x * w) + 14))
                py = max(28, min(h - 46, int(landmarks[lm_idx].y * h)))
                cv2.rectangle(img, (px - 4, py - 18), (px + len(short_label) * 11 + 22, py + 6), (30, 30, 220), -1)
                cv2.putText(img, f"! {short_label}", (px + 2, py), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2, cv2.LINE_AA)

        # 3. Bottom high-visibility visual alert bar
        alert_msg = "FIX: " + " | ".join(detail for _, _, detail in bad_tags)
        bx1, by1, bx2, by2 = 14, max(0, h - 44), max(15, w - 14), h - 10
        if bx2 > bx1 and by2 > by1:
            roi = img[by1:by2, bx1:bx2]
            roi_overlay = np.full_like(roi, (24, 24, 180))
            cv2.addWeighted(roi_overlay, 0.82, roi, 0.18, 0, roi)
        cv2.putText(img, alert_msg[:58], (24, h - 21), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 2, cv2.LINE_AA)
            
    def _draw_no_pose_warnings(self, img):
        cv2.putText(
            img,
            "NO POSE DETECTED",
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

        cv2.putText(
            img,
            "PLEASE FACE THE CAMERA",
            (30, 100),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

    def _draw_overlays(self, img, metrics, ex_type):
        if ex_type == "Squats":
            self._draw_squats_overlays(img, metrics)
        elif ex_type == "Push-ups":
            self._draw_pushup_overlays(img, metrics)
        elif ex_type == "Biceps Curls (Dumbbell)":
            self._draw_curl_overlays(img, metrics)
        elif ex_type == "Shoulder Press":
            self._draw_press_overlays(img, metrics)
        elif ex_type == "Lunges":
            self._draw_lunge_overlays(img, metrics)
        elif ex_type == "Jumping Jacks":
            self._draw_overlay_text(img, f"FORM: {metrics['jack_form']} | STANCE: {metrics['stance_ratio']}x")
        elif ex_type == "Pull-ups / Chin-ups":
            self._draw_overlay_text(img, f"PULL: {metrics['pull_status']} | KIP: {metrics['kip_status']}")
        elif ex_type == "Tricep Dips":
            self._draw_overlay_text(img, f"DEPTH: {metrics['dip_depth']} | LEAN: {metrics['lean_status']}")
        elif ex_type == "Plank Hold":
            self._draw_overlay_text(img, f"HOLD: {metrics['hold_seconds']}s | HIP: {metrics['hip_status']}")
        elif ex_type == "Mountain Climbers":
            self._draw_overlay_text(img, f"LEG: {metrics['active_leg']} | HIP: {metrics['hip_status']}")

    def _draw_overlay_text(self, img, text):
        h, _ = img.shape[:2]
        cv2.putText(img, text, (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)


    def _draw_squats_overlays(self, img, metrics):
        h, _ = img.shape[:2]

        cv2.putText(
            img,
            f"DEPTH: {metrics['depth_status']}",
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )
    
    def _draw_pushup_overlays(self, img, metrics):
        h, _ = img.shape[:2]

        cv2.putText(
            img,
            f"BODY: {metrics['body_alignment']} | HIP: {metrics['hip_status']}",
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )

    def _draw_curl_overlays(self, img, metrics):
        h, _ = img.shape[:2]

        cv2.putText(
            img,
            f"SWING: {metrics['swing_status']}",
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )

    def _draw_press_overlays(self, img, metrics):
        h, _ = img.shape[:2]

        cv2.putText(
            img,
            f"EXT: {metrics['extension_status']} | BACK: {metrics['back_arch_status']}",
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )

    def _draw_lunge_overlays(self, img, metrics):
        h, _ = img.shape[:2]

        cv2.putText(
            img,
            f"BALANCE: {metrics['balance_status']}",
            (20, h - 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )

    def recv(self, frame):
        image = np.asarray(
            cv2.flip(frame.to_ndarray(format="bgr24"), 1),
            dtype=np.uint8
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        )

        self._frame_timestamps_ms += 30
        result = self._landmarker.detect_for_video(mp_image, self._frame_timestamps_ms)

        if result.pose_landmarks:
            landmarks = result.pose_landmarks[0]

            ex_type = self.get_exercise()

            detector = self._detectors.get(ex_type)

            if detector:
                metrics = detector.process(landmarks)

                metrics["pose_detected"] = True
                self._smooth_metrics(metrics, ex_type)
                form_score, bad_joints, bad_tags, triplets, status_line = self._evaluate_form(metrics, ex_type)

                bilateral = self._compute_bilateral_angles(landmarks, triplets, ex_type)
                symmetric_exercises = {
                    "Squats", "Push-ups", "Biceps Curls (Dumbbell)", "Shoulder Press",
                    "Jumping Jacks", "Pull-ups / Chin-ups", "Tricep Dips",
                }
                if ex_type in symmetric_exercises and len(bilateral) == 2:
                    (_, lb_idx, _, l_deg), (_, rb_idx, _, r_deg) = bilateral
                    if abs(l_deg - r_deg) > 18:
                        bad_joints.update((lb_idx, rb_idx))
                        bad_tags.append((rb_idx, "SYMMETRY", f"Uneven L/R ({l_deg}deg vs {r_deg}deg)"))
                        form_score = max(25, form_score - 20)
                        metrics["symmetry_status"] = f"UNEVEN ({l_deg}/{r_deg}deg)"
                    else:
                        metrics["symmetry_status"] = "BALANCED"
                else:
                    metrics["symmetry_status"] = "N/A"

                tempo_bad = self._update_rep_quality(ex_type, metrics, bool(bad_joints))
                if tempo_bad:
                    bad_tags.append((triplets[0][1], "TEMPO", "TOO FAST — SLOW DOWN"))
                    form_score = max(25, form_score - 15)

                metrics["form_score"] = form_score
                metrics["bad_landmarks"] = [detail for _, _, detail in bad_tags]

                self._draw_skeleton(image, landmarks, bad_joints=bad_joints)
                self._draw_joint_arcs(image, landmarks, triplets, bad_joints)
                self._draw_pro_hud(image, ex_type, metrics, form_score, status_line)
                self._draw_visual_landmark_alerts(image, landmarks, bad_tags)

                self.set_latest_metrics(metrics)
            else:
                self._draw_skeleton(image, landmarks)
        else:
            self._draw_no_pose_warnings(image)
            
            with self._lock:
                if self._latest_metrics is not None:
                    self._latest_metrics["pose_detected"] = False
                else:
                    self._latest_metrics = {"pose_detected": False}

        return av.VideoFrame.from_ndarray(image, format="bgr24")
    