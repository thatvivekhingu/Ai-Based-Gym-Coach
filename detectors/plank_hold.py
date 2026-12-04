import time
from core.base_exercise import BaseExercise


class PlankHoldDetector(BaseExercise):
    STRAIGHT_THRESHOLD = 160
    MIN_VISIBILITY = 0.7
    HIP_SAG_TOLERANCE = 0.08

    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28

    def __init__(self):
        super().__init__()
        self.hold_seconds = 0.0
        self._last_good_ts = None

    def reset(self) -> None:
        self.reps = 0
        self.stage = None
        self.hold_seconds = 0.0
        self._last_good_ts = None

    def process(self, landmarks) -> dict:
        if landmarks[self.LEFT_HIP].visibility >= landmarks[self.RIGHT_HIP].visibility:
            shoulder_idx, hip_idx, ankle_idx = self.LEFT_SHOULDER, self.LEFT_HIP, self.LEFT_ANKLE
        else:
            shoulder_idx, hip_idx, ankle_idx = self.RIGHT_SHOULDER, self.RIGHT_HIP, self.RIGHT_ANKLE

        body_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, ankle_idx),
        )

        expected_hip_y = (landmarks[shoulder_idx].y + landmarks[ankle_idx].y) / 2.0
        hip_deviation = landmarks[hip_idx].y - expected_hip_y

        if body_angle > self.STRAIGHT_THRESHOLD:
            body_alignment = "Straight"
        elif body_angle > 140:
            body_alignment = "Slight Bend"
        else:
            body_alignment = "Poor Form"

        if abs(hip_deviation) <= self.HIP_SAG_TOLERANCE:
            hip_status = "LEVEL"
        elif hip_deviation > self.HIP_SAG_TOLERANCE:
            hip_status = "SAGGING"
        else:
            hip_status = "PIKED UP"

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[hip_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[ankle_idx].visibility >= self.MIN_VISIBILITY
        )

        now = time.time()
        good_hold = key_landmarks_visible and body_angle > self.STRAIGHT_THRESHOLD and abs(hip_deviation) <= self.HIP_SAG_TOLERANCE
        if good_hold:
            if self._last_good_ts is not None:
                self.hold_seconds += min(1.0, max(0.0, now - self._last_good_ts))
            self._last_good_ts = now
            self.stage = "holding"
        else:
            self._last_good_ts = None
            self.stage = "paused"

        self.reps = int(self.hold_seconds)

        return {
            "reps": self.reps,
            "hold_seconds": int(self.hold_seconds),
            "body_alignment": body_alignment,
            "hip_status": hip_status,
        }
