from core.base_exercise import BaseExercise


class JumpingJacksDetector(BaseExercise):
    ARM_UP_THRESHOLD = 145
    ARM_DOWN_THRESHOLD = 45
    STANCE_OPEN_RATIO = 1.35
    STANCE_CLOSED_RATIO = 1.20
    MIN_VISIBILITY = 0.7

    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_WRIST = 15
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
        left_arm_angle = self.calculate_angle(
            self.get_point(landmarks, self.LEFT_HIP),
            self.get_point(landmarks, self.LEFT_SHOULDER),
            self.get_point(landmarks, self.LEFT_WRIST),
        )
        right_arm_angle = self.calculate_angle(
            self.get_point(landmarks, self.RIGHT_HIP),
            self.get_point(landmarks, self.RIGHT_SHOULDER),
            self.get_point(landmarks, self.RIGHT_WRIST),
        )
        arm_angle = (left_arm_angle + right_arm_angle) / 2.0

        hip_width = max(0.05, abs(landmarks[self.LEFT_HIP].x - landmarks[self.RIGHT_HIP].x))
        ankle_spread = abs(landmarks[self.LEFT_ANKLE].x - landmarks[self.RIGHT_ANKLE].x)
        stance_ratio = ankle_spread / hip_width

        required_idxs = (
            self.LEFT_SHOULDER, self.RIGHT_SHOULDER,
            self.LEFT_WRIST, self.RIGHT_WRIST,
            self.LEFT_HIP, self.RIGHT_HIP,
            self.LEFT_ANKLE, self.RIGHT_ANKLE,
        )
        key_landmarks_visible = all(landmarks[i].visibility >= self.MIN_VISIBILITY for i in required_idxs)

        if key_landmarks_visible:
            if arm_angle > self.ARM_UP_THRESHOLD and stance_ratio >= self.STANCE_OPEN_RATIO:
                self.stage = "up"

            if arm_angle < self.ARM_DOWN_THRESHOLD and stance_ratio < self.STANCE_CLOSED_RATIO and self.stage == "up":
                self.stage = "down"
                self.reps += 1

        if arm_angle > self.ARM_UP_THRESHOLD and stance_ratio >= self.STANCE_OPEN_RATIO:
            jack_form = "FULL RANGE"
        elif arm_angle > self.ARM_UP_THRESHOLD and stance_ratio < self.STANCE_OPEN_RATIO:
            jack_form = "FEET NARROW"
        elif stance_ratio >= self.STANCE_OPEN_RATIO and arm_angle <= self.ARM_UP_THRESHOLD:
            jack_form = "ARMS LOW"
        else:
            jack_form = "READY"

        return {
            "reps": self.reps,
            "arm_angle": int(arm_angle),
            "stance_ratio": round(stance_ratio, 2),
            "jack_form": jack_form,
        }
