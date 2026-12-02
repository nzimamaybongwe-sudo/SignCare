"""
SignCare Phase 2 ML Module — Hand Landmark Feature Extraction & Baseline Classifier
Supports consented landmark vector classification for Eswatini healthcare signs.
"""
import math
from typing import List, Tuple, Dict


def normalize_landmarks(landmarks: List[Tuple[float, float, float]]) -> List[float]:
    """Normalize 21 (x, y, z) hand landmarks relative to wrist (index 0) and palm scale."""
    if len(landmarks) != 21:
        raise ValueError("Expected 21 hand landmarks.")
    wx, wy, wz = landmarks[0]
    shifted = [(x - wx, y - wy, z - wz) for x, y, z in landmarks]
    scale = max(
        math.sqrt(x * x + y * y + z * z) for x, y, z in shifted
    ) or 1.0
    return [coord / scale for pt in shifted for coord in pt]


def classify_finger_state(landmarks: List[Tuple[float, float, float]]) -> Dict[str, object]:
    """Rule-based baseline classifier over 21 MediaPipe landmarks."""
    if len(landmarks) != 21:
        return {"label": "UNKNOWN", "confidence": 0.0}

    tips = [8, 12, 16, 20]
    pips = [6, 10, 14, 18]
    extended = sum(1 for t, p in zip(tips, pips) if landmarks[t][1] < landmarks[p][1])

    mapping = {
        4: ("HELLO", 0.91),
        0: ("HELP_URGENT", 0.87),
        1: ("PAIN", 0.85),
        2: ("HEADACHE", 0.82),
        3: ("FEVER", 0.80),
    }
    label, conf = mapping.get(extended, ("UNKNOWN", 0.50))
    return {"label": label, "confidence": conf}
