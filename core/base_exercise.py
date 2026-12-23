import math 
from abc import ABC, abstractmethod


class BaseExercise(ABC):
    def __init__(self):
        self.reps = 0
        self.stage = None

    def calculate_angle(self, a, b, c):
        ax, ay = a[0] - b[0], a[1] - b[1]
        cx, cy = c[0] - b[0], c[1] - b[1]

        dot = ax * cx + ay * cy

        mag_a = math.sqrt(ax ** 2 + ay ** 2)
        mag_c = math.sqrt(cx ** 2 + cy ** 2)

        if mag_a * mag_c == 0:
            return 0.0

        cos_angle = max(-1.0, min(1.0, dot / (mag_a * mag_c)))

        return math.degrees(math.acos(cos_angle))

    def get_point(self, landmarks, idx):
        p = landmarks[idx]

        return (p.x, p.y)

    def calc_normalized_hip_deviation(self, landmarks, shoulder_idx, hip_idx, ankle_idx):
        """Return vertical hip deviation normalized by torso length so thresholds are distance-independent."""
        shoulder = landmarks[shoulder_idx]
        hip = landmarks[hip_idx]
        ankle = landmarks[ankle_idx]
        torso_len = max(0.08, math.hypot(shoulder.x - hip.x, shoulder.y - hip.y))
        expected_hip_y = (shoulder.y + ankle.y) / 2.0
        return (hip.y - expected_hip_y) / torso_len

    @abstractmethod
    def process(self, landmarks):
        pass

    @abstractmethod
    def reset(self):
        pass