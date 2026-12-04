from core.base_exercise import BaseExercise


class MountainClimbersDetector(BaseExercise):
    DRIVE_THRESHOLD = 85
    EXTEND_THRESHOLD = 135
    MIN_VISIBILITY = 0.7
    HIP_SAG_TOLERANCE = 0.09

    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28

    def __init__(self):
        super().__init__()
        self._last_leg = None

    def reset(self) -> None:
        self.reps = 0
        self.stage = None
        self._last_leg = None

    def process(self, landmarks) -> dict:
        left_drive = self.calculate_angle(
            self.get_point(landmarks, self.LEFT_SHOULDER),
            self.get_point(landmarks, self.LEFT_HIP),
            self.get_point(landmarks, self.LEFT_KNEE),
        )
        right_drive = self.calculate_angle(
            self.get_point(landmarks, self.RIGHT_SHOULDER),
            self.get_point(landmarks, self.RIGHT_HIP),
            self.get_point(landmarks, self.RIGHT_KNEE),
        )

        if left_drive <= right_drive:
            drive_angle = left_drive
            active_leg = "LEFT"
            shoulder_idx, hip_idx, knee_idx, ankle_idx = (
                self.LEFT_SHOULDER, self.LEFT_HIP, self.LEFT_KNEE, self.RIGHT_ANKLE
            )
        else:
            drive_angle = right_drive
            active_leg = "RIGHT"
            shoulder_idx, hip_idx, knee_idx, ankle_idx = (
                self.RIGHT_SHOULDER, self.RIGHT_HIP, self.RIGHT_KNEE, self.LEFT_ANKLE
            )

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[hip_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[knee_idx].visibility >= self.MIN_VISIBILITY
        )

        if key_landmarks_visible:
            if drive_angle < self.DRIVE_THRESHOLD:
                if self.stage != "drive" or self._last_leg != active_leg:
                    self.stage = "drive"
                    self._last_leg = active_leg
            elif drive_angle > self.EXTEND_THRESHOLD and self.stage == "drive":
                self.stage = "extend"
                self.reps += 1

        expected_hip_y = (landmarks[shoulder_idx].y + landmarks[ankle_idx].y) / 2.0
        hip_deviation = landmarks[hip_idx].y - expected_hip_y

        if abs(hip_deviation) <= self.HIP_SAG_TOLERANCE:
            hip_status = "LEVEL"
        elif hip_deviation > self.HIP_SAG_TOLERANCE:
            hip_status = "SAGGING"
        else:
            hip_status = "PIKED UP"

        return {
            "reps": self.reps,
            "knee_drive_angle": int(drive_angle),
            "active_leg": active_leg,
            "hip_status": hip_status,
        }
