import hashlib
import json
import os
from datetime import UTC
from uuid import uuid4

from ...platform.models import AssistedDraft
from . import language, repository as repo


def enabled():
    return os.getenv("HEALTHLINK_ASSIST") == "synthetic"


def trends(points, days):
    result = []
    for metric, unit in (("pulse", "bpm"), ("weight", "kg")):
        rows = [r for r in points if r["metric"] == metric and r["unit"] == unit]
        dates = {r["observed_at"].astimezone(UTC).date() for r in rows}
        result.append(dict(metric=metric, unit=unit, count=len(rows), days_without_data=days-len(dates),
            first=rows[0] if rows else None, latest=rows[-1] if rows else None,
            change=round(rows[-1]["value"]-rows[0]["value"], 3) if len(rows)>1 else None))
    return result


def evidence(s, plan_id, days):
    data = repo.context(s, plan_id, days)
    points = data.pop("points")
    data["trends"] = trends(points, days)
    return data


def snapshot(data):
    # Only extract facts already in the evidence. The reviewer cannot supply citation IDs.
    facts = [{k: v for k, v in row.items()} for row in data["trends"] if row["count"]]
    if not facts:
        return None
    return dict(model=language.VERSION, facts=facts, goal=data["goal"],
                plan_id=data["plan_id"], plan_version=data["plan_version"],
                education=data["education"], message=data["message"], start=data["start"],
                due=data["due"], adherence=data["adherence"], **language.suggest(data["message"]))


def encode(value):
    return json.dumps(value, sort_keys=True, default=str, allow_nan=False)


def verify(s, draft, data):
    current = snapshot(data)
    if not current or draft.revision != data["revision"] or draft.snapshot != encode(current):
        s.deny(409)
    if not enabled():
        s.deny(503)


def generate(s, body):
    if not enabled():
        s.deny(503)
    data = evidence(s, body.plan_id, body.days)
    output = snapshot(data)
    if not output:
        s.deny(422)
    text = encode(output)
    draft = repo.pending(s, body.plan_id, body.days)
    if not draft or draft.snapshot != text:
        draft = AssistedDraft(clinic_id=s.clinic, draft_id=uuid4(), plan_id=body.plan_id,
            provider=s.actor, days=body.days, revision=data["revision"], model=language.VERSION,
            snapshot=text, fingerprint=hashlib.sha256(text.encode()).hexdigest(), created=repo.now())
        verify(s, draft, evidence(s, body.plan_id, body.days))
        s.db.add(draft)
        event = "care.drafted"
    else:
        verify(s, draft, data)
        event = None
    s.target = draft.draft_id
    return dict(draft_id=draft.draft_id, model=draft.model, evidence=data,
                category=output["category"], translation=output["translation"], reply=output["reply"]), event


def decide(s, body):
    draft = s.db.get(AssistedDraft, (s.clinic, s.target))
    if not draft or draft.provider != s.actor:
        s.deny()
    data = evidence(s, draft.plan_id, draft.days)
    if body.decision == "approved":
        verify(s, draft, data)
    repo.finish(s, draft, body)
