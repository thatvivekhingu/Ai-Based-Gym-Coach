from groq import NotFoundError
from services.config.workout_config import PROMPT


class LLMCoach:
    FALLBACK_MODELS = (
        "openai/gpt-oss-20b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
    )

    def __init__(self, groq_client):
        self.client = groq_client
        self.history = []
        self.system_prompt = PROMPT
        self.model = self.FALLBACK_MODELS[0]

    def give_feedback(self, event, issue, exercise=None, metrics=None):
        parts = [f"Event: {event}"]
        if exercise:
            parts.append(f"Exercise: {exercise}")
        if issue:
            parts.append(f"Telemetry: {issue}")
        elif metrics:
            live = ", ".join(f"{k}={v}" for k, v in metrics.items() if k != "pose_detected")
            if live:
                parts.append(f"Telemetry: {live}")
        prompt = " | ".join(parts)

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history[-10:],
            {"role": "user", "content": prompt},
        ]

        candidates = [self.model] + [m for m in self.FALLBACK_MODELS if m != self.model]
        response = None
        last_err = None
        for model_name in candidates:
            try:
                response = self.client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=0.4,
                    max_tokens=256,
                )
                self.model = model_name
                break
            except NotFoundError as exc:
                last_err = exc
                continue

        if response is None:
            raise last_err

        text = response.choices[0].message.content.strip()
        self.history.append({"role": "assistant", "content": text})

        return text
    