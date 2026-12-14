"""Local, closed vocabulary. No network, chart access, tools or autonomous actions."""
import re

VERSION = "extractive-en-hi-v1"
PHRASES = {
    "meri appointment kab hai": "When is my appointment?",
    "mujhe apni report chahiye": "I would like my report.",
    "meri reading save nahi hui": "My reading was not saved.",
}
TOPICS = {
    "Scheduling": {"appointment", "schedule", "visit"},
    "Records": {"report", "records", "copy"},
    "Readings": {"reading", "readings", "journal"},
}
REPLIES = {
    "Scheduling": "Could you confirm which visit you are asking about?",
    "Records": "Which record would you like the team to review?",
    "Readings": "Could you confirm the date of the reading?",
}


def suggest(message):
    phrase = message.strip().casefold().rstrip("?.!")
    translation = PHRASES.get(phrase)
    tokens = set(re.findall(r"[a-z]+", (translation or phrase).casefold()))
    topics = [topic for topic, words in TOPICS.items() if tokens & words]
    if len(topics) != 1 or tokens & {"urgent", "emergency", "help", "pain", "immediately"}:
        return dict(category="Manual review", translation=translation, reply=None)
    return dict(category=topics[0], translation=translation, reply=REPLIES[topics[0]])
