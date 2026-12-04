from core.base_exercise import BaseExercise


class PullUpsDetector(BaseExercise):
    HANG_THRESHOLD = 160
    TOP_THRESHOLD = 60
    MIN_VISIBILITY = 0.7
    KIP_TOLERANCE = 0.08

    LEFT_SHOULDER = 11
    LEFT_ELBOW = 13
    LEFT_WRIST = 15
    RIGHT_SHOULDER = 12
    RIGHT_ELBOW = 14
    RIGHT_WRIST = 16
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28

    def __init__(self):
        super().__init__()

    def reset(self) -> None:
        self.reps = 0
        self.stage = None

    def process(self, landmarks) -> dict:
        if landmarks[self.LEFT_ELBOW].visibility >= landmarks[self.RIGHT_ELBOW].visibility:
            shoulder_idx, elbow_idx, wrist_idx = self.LEFT_SHOULDER, self.LEFT_ELBOW, self.LEFT_WRIST
            hip_idx, ankle_idx = self.LEFT_HIP, self.LEFT_ANKLE
        else:
            shoulder_idx, elbow_idx, wrist_idx = self.RIGHT_SHOULDER, self.RIGHT_ELBOW, self.RIGHT_WRIST
            hip_idx, ankle_idx = self.RIGHT_HIP, self.RIGHT_ANKLE

        elbow_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, elbow_idx),
            self.get_point(landmarks, wrist_idx),
        )

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[elbow_idx].visibility >= self.MIN_VISIBILITY
            and landmarks[wrist_idx].visibility >= self.MIN_VISIBILITY
        )

        if key_landmarks_visible:
            if elbow_angle > self.HANG_THRESHOLD:
                self.stage = "down"

            if elbow_angle < self.TOP_THRESHOLD and self.stage == "down":
                self.stage = "up"
                self.reps += 1

        if elbow_angle < self.TOP_THRESHOLD:
            pull_status = "CHIN OVER BAR"
        elif elbow_angle > self.HANG_THRESHOLD:
            pull_status = "DEAD HANG"
        elif elbow_angle <= 120:
            pull_status = "PULLING"
        else:
            pull_status = "MID-RANGE"

        if landmarks[hip_idx].visibility >= 0.5 and landmarks[ankle_idx].visibility >= 0.5:
            kip_offset = abs(landmarks[hip_idx].x - landmarks[ankle_idx].x)
            kip_status = "STRICT FORM" if kip_offset <= self.KIP_TOLERANCE else "KIPPING"
        else:
            kip_status = "STRICT FORM"

        return {
            "reps": self.reps,
            "elbow_angle": int(elbow_angle),
            "pull_status": pull_status,
            "kip_status": kip_status,
        }
