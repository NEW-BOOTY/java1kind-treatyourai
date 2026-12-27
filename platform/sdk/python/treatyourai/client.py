# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""TreatYourAI Python client (stdlib only).

TreatYourAI is AI recognition / feedback / evaluation infrastructure.
Recognition, feedback, and evaluation are separate concepts. A reward or
recognition record never grants privileges, never certifies correctness,
and never changes model weights.

Status: TECHNICAL_BETA — not production-qualified.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence

__all__ = ["TreatYourAIClient", "TreatYourAIError", "Criterion", "EVENT_TYPES"]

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

JsonObject = Dict[str, Any]


@dataclass
class Criterion:
    """One evaluation criterion."""

    name: str
    score: float
    max_score: float
    weight: Optional[float] = None

    def to_dict(self) -> JsonObject:
        out: JsonObject = {
            "name": self.name,
            "score": self.score,
            "max_score": self.max_score,
        }
        if self.weight is not None:
            out["weight"] = self.weight
        return out


class TreatYourAIError(Exception):
    """Raised for API errors and exhausted network retries."""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        code: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.correlation_id = correlation_id

    def __str__(self) -> str:  # pragma: no cover - trivial
        parts = [self.message]
        if self.status is not None:
            parts.append(f"status={self.status}")
        if self.code:
            parts.append(f"code={self.code}")
        if self.correlation_id:
            parts.append(f"correlation_id={self.correlation_id}")
        return " ".join(parts)


def _clean(payload: Mapping[str, Any]) -> JsonObject:
    return {k: v for k, v in payload.items() if v is not None}


class TreatYourAIClient:
    """Client for the TreatYourAI REST API (paths under ``/v1``).

    Args:
        base_url: API base URL (default ``http://127.0.0.1:8765``).
        api_key: Bearer API key or session token.
        organization_id: Optional organization scope, sent as
            ``X-Organization-Id``.
        timeout: Per-request timeout in seconds.
        max_retries: Retries (after the first attempt) on HTTP 429/5xx
            and network errors, with exponential backoff. A
            ``Retry-After`` response header, when present and parseable
            as seconds, takes precedence (capped at 30s).
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8765",
        api_key: str = "",
        organization_id: Optional[str] = None,
        timeout: float = 10,
        max_retries: int = 2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.organization_id = organization_id
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))

    # -- transport -----------------------------------------------------

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: Optional[Mapping[str, Any]] = None,
        params: Optional[Mapping[str, Any]] = None,
        extra_headers: Optional[Mapping[str, str]] = None,
    ) -> JsonObject:
        url = self.base_url + path
        if params:
            clean_params = {k: v for k, v in params.items() if v is not None}
            if clean_params:
                url += "?" + urllib.parse.urlencode(clean_params)

        data = None
        headers: Dict[str, str] = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(dict(body)).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if self.organization_id:
            headers["X-Organization-Id"] = self.organization_id
        if extra_headers:
            headers.update(extra_headers)

        last_error: Optional[TreatYourAIError] = None
        for attempt in range(self.max_retries + 1):
            request = urllib.request.Request(
                url, data=data, headers=headers, method=method
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", errors="replace")
                error = self._parse_error(exc.code, raw)
                if exc.code == 429 or 500 <= exc.code < 600:
                    last_error = error
                    if attempt < self.max_retries:
                        self._sleep_before_retry(attempt, exc.headers)
                        continue
                raise error from None
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = TreatYourAIError(
                    f"Network error contacting TreatYourAI API: {exc}",
                    code="network_error",
                )
                if attempt < self.max_retries:
                    self._sleep_before_retry(attempt, None)
                    continue
                raise last_error from None
        # Unreachable in practice; keeps type checkers happy.
        raise last_error or TreatYourAIError("Request failed", code="unknown")

    @staticmethod
    def _parse_error(status: int, raw: str) -> TreatYourAIError:
        code: Optional[str] = None
        message = raw.strip() or f"HTTP {status}"
        correlation_id: Optional[str] = None
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            parsed = None
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict):
                code = err.get("code")
                message = err.get("message") or message
            correlation_id = parsed.get("correlation_id")
        return TreatYourAIError(
            str(message), status=status, code=code, correlation_id=correlation_id
        )

    @staticmethod
    def _sleep_before_retry(attempt: int, headers: Any) -> None:
        delay = 0.5 * (2**attempt)
        if headers is not None:
            retry_after = headers.get("Retry-After")
            if retry_after is not None:
                try:
                    delay = min(max(float(retry_after), 0.0), 30.0)
                except (TypeError, ValueError):
                    pass  # HTTP-date form unsupported; keep backoff.
        if delay > 0:
            time.sleep(delay)

    # -- API methods ---------------------------------------------------

    def health(self) -> JsonObject:
        return self._request("GET", "/health")

    def register_agent(
        self,
        name: str,
        description: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
    ) -> JsonObject:
        return self._request(
            "POST",
            "/v1/agents",
            body=_clean(
                {
                    "name": name,
                    "description": description,
                    "model": model,
                    "provider": provider,
                    "metadata": dict(metadata) if metadata else None,
                }
            ),
        )

    def list_agents(
        self, *, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> JsonObject:
        return self._request(
            "GET", "/v1/agents", params={"limit": limit, "offset": offset}
        )

    def get_agent(self, agent_id: str) -> JsonObject:
        return self._request(
            "GET", f"/v1/agents/{urllib.parse.quote(agent_id, safe='')}"
        )

    def update_agent(self, agent_id: str, **fields: Any) -> JsonObject:
        """PATCH an agent; pass any of name/description/model/provider/metadata."""
        return self._request(
            "PATCH",
            f"/v1/agents/{urllib.parse.quote(agent_id, safe='')}",
            body=_clean(fields),
        )

    def agent_history(
        self,
        agent_id: str,
        *,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> JsonObject:
        return self._request(
            "GET",
            f"/v1/agents/{urllib.parse.quote(agent_id, safe='')}/history",
            params={"limit": limit, "offset": offset},
        )

    def submit_event(
        self,
        event_type: str,
        agent_id: Optional[str] = None,
        task_id: Optional[str] = None,
        feedback: Optional[Mapping[str, Any]] = None,
        recognition: Optional[Mapping[str, Any]] = None,
        evaluation: Optional[Mapping[str, Any]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> JsonObject:
        """Submit an event. ``event_type`` should be one of EVENT_TYPES.

        When ``idempotency_key`` is given it is sent both in the body and
        as the ``Idempotency-Key`` header.
        """
        body = _clean(
            {
                "event_type": event_type,
                "agent_id": agent_id,
                "task_id": task_id,
                "feedback": dict(feedback) if feedback else None,
                "recognition": dict(recognition) if recognition else None,
                "evaluation": dict(evaluation) if evaluation else None,
                "metadata": dict(metadata) if metadata else None,
                "idempotency_key": idempotency_key,
            }
        )
        extra = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        return self._request("POST", "/v1/events", body=body, extra_headers=extra)

    def list_events(
        self,
        *,
        agent_id: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> JsonObject:
        return self._request(
            "GET",
            "/v1/events",
            params={
                "agent_id": agent_id,
                "event_type": event_type,
                "limit": limit,
                "offset": offset,
            },
        )

    def get_event(self, event_id: str) -> JsonObject:
        return self._request(
            "GET", f"/v1/events/{urllib.parse.quote(event_id, safe='')}"
        )

    def submit_feedback(
        self,
        agent_id: str,
        kind: Optional[str] = None,
        category: Optional[str] = None,
        message: Optional[str] = None,
        score: Optional[float] = None,
        task_id: Optional[str] = None,
    ) -> JsonObject:
        return self._request(
            "POST",
            "/v1/feedback",
            body=_clean(
                {
                    "agent_id": agent_id,
                    "task_id": task_id,
                    "kind": kind,
                    "category": category,
                    "message": message,
                    "score": score,
                }
            ),
        )

    def list_feedback(
        self,
        *,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> JsonObject:
        return self._request(
            "GET",
            "/v1/feedback",
            params={"agent_id": agent_id, "limit": limit, "offset": offset},
        )

    def submit_evaluation(
        self,
        agent_id: str,
        criteria: Sequence[Any],
        evaluator_type: Optional[str] = None,
        task_id: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> JsonObject:
        """Submit an evaluation. ``criteria`` items may be Criterion
        dataclasses or plain dicts with name/score/max_score[/weight]."""
        normalized: List[JsonObject] = [
            c.to_dict() if isinstance(c, Criterion) else dict(c) for c in criteria
        ]
        return self._request(
            "POST",
            "/v1/evaluations",
            body=_clean(
                {
                    "agent_id": agent_id,
                    "task_id": task_id,
                    "evaluator_type": evaluator_type,
                    "criteria": normalized,
                    "notes": notes,
                }
            ),
        )

    def list_evaluations(
        self,
        *,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> JsonObject:
        return self._request(
            "GET",
            "/v1/evaluations",
            params={"agent_id": agent_id, "limit": limit, "offset": offset},
        )

    def list_rewards(
        self, *, limit: Optional[int] = None, offset: Optional[int] = None
    ) -> JsonObject:
        return self._request(
            "GET", "/v1/rewards", params={"limit": limit, "offset": offset}
        )

    def issue_recognition(
        self,
        agent_id: str,
        reward_id: Optional[str] = None,
        level: Optional[str] = None,
        message: Optional[str] = None,
        reason: Optional[str] = None,
        task_id: Optional[str] = None,
    ) -> JsonObject:
        """Issue a recognition record. Recognition is a labeled signal
        only: it grants no privileges and certifies no correctness."""
        return self._request(
            "POST",
            "/v1/recognition",
            body=_clean(
                {
                    "agent_id": agent_id,
                    "reward_id": reward_id,
                    "level": level,
                    "message": message,
                    "reason": reason,
                    "task_id": task_id,
                }
            ),
        )

    def list_recognition(
        self,
        *,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> JsonObject:
        return self._request(
            "GET",
            "/v1/recognition",
            params={"agent_id": agent_id, "limit": limit, "offset": offset},
        )

    def analytics(self, *, agent_id: Optional[str] = None) -> JsonObject:
        return self._request(
            "GET", "/v1/analytics/performance", params={"agent_id": agent_id}
        )


# Copyright © 2026 Devin B. Royal. All Rights Reserved.
