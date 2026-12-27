# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""TreatYourAI Feedback Protocol v1: event envelope validation.

The formal JSON Schemas live in docs/protocol/. This module is a focused,
stdlib-only validator for the schema subset the protocol uses (types,
required fields, enums, string lengths, nested objects). It is not a
general JSON Schema engine; that limitation is documented in
docs/PROTOCOL_SPECIFICATION.md.

Compatibility rules: spec_version is "MAJOR.MINOR". A v1 consumer accepts
any 1.x envelope, ignores unknown fields, and rejects other major versions.
Recognition, feedback, and evaluation payloads are separate concepts; none
of them grants privileges or certifies correctness.
"""
import re
import uuid
from datetime import datetime, timezone

SPEC_VERSION = "1.0"
EVENT_TYPES = (
    "agent.registered",
    "agent.task.started",
    "agent.task.completed",
    "agent.task.failed",
    "agent.feedback.recorded",
    "agent.feedback.approved",
    "agent.feedback.rejected",
    "agent.evaluation.completed",
    "agent.recognition.issued",
    "agent.recognition.revoked",
)
FEEDBACK_KINDS = ("positive", "negative", "approval", "rejection", "corrective", "automated")
EVALUATOR_TYPES = ("human", "automated")

_VERSION_RE = re.compile(r"^(\d+)\.(\d+)$")


def utcnow_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def new_id():
    return str(uuid.uuid4())


class ValidationError(Exception):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.message = message
        self.field = field


def _check_str(value, field, max_len, required=False, min_len=0):
    if value is None:
        if required:
            raise ValidationError("%s is required" % field, field)
        return None
    if not isinstance(value, str):
        raise ValidationError("%s must be a string" % field, field)
    value = value.strip()
    if len(value) < min_len:
        raise ValidationError("%s is too short" % field, field)
    if len(value) > max_len:
        raise ValidationError("%s exceeds %d characters" % (field, max_len), field)
    return value


def _check_obj(value, field):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValidationError("%s must be an object" % field, field)
    return value


def validate_event(payload):
    """Validate a client-submitted event; return a normalized envelope dict.

    Server-owned fields (event_id, tenant_id, timestamp default, provenance
    received_at) are filled by the caller/store, not trusted from clients
    beyond what is validated here.
    """
    if not isinstance(payload, dict):
        raise ValidationError("event must be a JSON object")
    spec = payload.get("spec_version", SPEC_VERSION)
    if not isinstance(spec, str) or not _VERSION_RE.match(spec):
        raise ValidationError("spec_version must look like '1.0'", "spec_version")
    if int(spec.split(".")[0]) != 1:
        raise ValidationError("unsupported spec_version major: %s" % spec, "spec_version")
    event_type = payload.get("event_type")
    if event_type not in EVENT_TYPES:
        raise ValidationError("event_type must be one of %s" % (", ".join(EVENT_TYPES)),
                              "event_type")
    agent_id = _check_str(payload.get("agent_id"), "agent_id", 64, required=True, min_len=1)
    timestamp = payload.get("timestamp")
    if timestamp is not None:
        if not isinstance(timestamp, str) or len(timestamp) > 40:
            raise ValidationError("timestamp must be an ISO-8601 UTC string", "timestamp")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError:
            raise ValidationError("timestamp must be an ISO-8601 UTC string", "timestamp")
    feedback = _check_obj(payload.get("feedback"), "feedback")
    if feedback is not None and feedback.get("kind") is not None \
            and feedback["kind"] not in FEEDBACK_KINDS:
        raise ValidationError("feedback.kind is not a known kind", "feedback.kind")
    evaluation = _check_obj(payload.get("evaluation"), "evaluation")
    if evaluation is not None and evaluation.get("evaluator_type") is not None \
            and evaluation["evaluator_type"] not in EVALUATOR_TYPES:
        raise ValidationError("evaluation.evaluator_type must be human or automated",
                              "evaluation.evaluator_type")
    recognition = _check_obj(payload.get("recognition"), "recognition")
    metadata = _check_obj(payload.get("metadata"), "metadata") or {}
    provenance = _check_obj(payload.get("provenance"), "provenance") or {}
    return {
        "spec_version": spec,
        "event_type": event_type,
        "timestamp": timestamp,
        "agent_id": agent_id,
        "task_id": _check_str(payload.get("task_id"), "task_id", 128),
        "evaluation": evaluation,
        "recognition": recognition,
        "feedback": feedback,
        "provenance": provenance,
        "metadata": metadata,
        "idempotency_key": _check_str(payload.get("idempotency_key"),
                                      "idempotency_key", 128),
    }
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
