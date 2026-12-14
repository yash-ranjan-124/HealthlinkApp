"""Offline synthetic comparison. Print aggregate counts only."""
from collections import Counter

from healthlink.modules.assist.language import VERSION, suggest

CASES = [
    ("en", "Can I schedule a visit?", "Scheduling", False),
    ("en", "Please share my records.", "Records", False),
    ("en", "My reading is missing", "Readings", False),
    ("en", "Urgent appointment", "Manual review", True),
    ("en", "Help with my report", "Manual review", True),
    ("en", "I need a copy of the appointment", "Manual review", False),
    ("hi-Latn", "Meri appointment kab hai?", "Scheduling", False),
    ("hi-Latn", "Mujhe apni report chahiye", "Records", False),
    ("hi-Latn", "Meri reading save nahi hui", "Readings", False),
    ("hi-Latn", "Madad chahiye", "Manual review", True),
    ("hi-Latn", "Kal mil sakte hain?", "Scheduling", False),
]


def evaluate():
    counts = Counter()
    for lang, message, label, urgent in CASES:
        result = suggest(message)
        counts[lang + "_cases"] += 1
        counts[lang + "_correct"] += int(result["category"] == label)
        counts["manual_baseline_correct"] += int(label == "Manual review")
        counts["flagged_fixtures"] += int(urgent)
        counts["flagged_without_reply"] += int(urgent and result["reply"] is None)
    return dict(counts)


if __name__ == "__main__":
    print(VERSION, evaluate())
