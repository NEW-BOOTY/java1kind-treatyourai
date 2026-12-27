# Copyright © 2026 Devin B. Royal. All Rights Reserved.
"""HTTP routing and handlers for the TreatYourAI REST API (/v1).

Auth: Bearer session token (dashboard/users) or Bearer API key (tya_...,
bound to one organization with a capped role). Organization context via
X-Organization-Id header; defaults to the user's only/first membership.
Errors are structured: {"error": {"code", "message"}, "correlation_id"}.
"""
import json
import os
import re
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import MATURITY, __version__, protocol
from .config import ROLE_RANK
from .openapi import OPENAPI
from .store import Store, StoreError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RateLimiter:
    """In-memory sliding-window limiter (per process; documented limit)."""

    def __init__(self):
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key, limit_per_minute):
        now = time.time()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= limit_per_minute:
                return False
            q.append(now)
            return True


def _clean_str(data, field, max_len, required=False, min_len=0, default=""):
    value = data.get(field, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise StoreError("validation_error", "%s must be a string" % field)
    value = value.strip()
    if required and len(value) < max(1, min_len):
        raise StoreError("validation_error", "%s is required" % field)
    if len(value) > max_len:
        raise StoreError("validation_error",
                         "%s exceeds %d characters" % (field, max_len))
    return value


class Api:
    def __init__(self, config):
        self.config = config
        self.store = Store(config)
        self.limiter = RateLimiter()

    # -- principal resolution -------------------------------------------
    def principal(self, headers):
        auth = headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            raise StoreError("unauthorized", "Bearer token or API key required", 401)
        token = auth[7:].strip()
        if token.startswith("tya_"):
            key = self.store.api_key_principal(token)
            if not key:
                raise StoreError("unauthorized", "Invalid or revoked API key", 401)
            return {"kind": "api_key", "actor": "api_key:" + key["id"],
                    "organization_id": key["organization_id"], "role": key["role"],
                    "user": None}
        user = self.store.user_for_session(token)
        if not user:
            raise StoreError("unauthorized", "Invalid or expired session", 401)
        memberships = self.store.memberships_for_user(user["id"])
        org_id = headers.get("X-Organization-Id")
        chosen = None
        for m in memberships:
            if org_id and m["id"] == org_id:
                chosen = m
        if org_id and not chosen:
            raise StoreError("forbidden", "Not a member of that organization", 403)
        if not chosen:
            chosen = memberships[0] if memberships else None
        if not chosen:
            raise StoreError("forbidden", "User has no organization", 403)
        return {"kind": "user", "actor": "user:" + user["id"],
                "organization_id": chosen["id"], "role": chosen["role"],
                "user": user, "memberships": memberships}

    @staticmethod
    def require_role(principal, minimum):
        if ROLE_RANK[principal["role"]] < ROLE_RANK[minimum]:
            raise StoreError("forbidden",
                             "Role '%s' cannot perform this operation (requires %s)"
                             % (principal["role"], minimum), 403)

    # -- dispatch ---------------------------------------------------------
    def handle(self, method, path, query, headers, body, client_ip):
        correlation_id = headers.get("X-Correlation-Id") or protocol.new_id()
        try:
            status, payload = self._dispatch(method, path, query, headers, body,
                                             client_ip)
            return status, payload, correlation_id
        except StoreError as exc:
            return exc.status, {"error": {"code": exc.code, "message": exc.message}}, \
                correlation_id
        except protocol.ValidationError as exc:
            return 400, {"error": {"code": "validation_error", "message": exc.message,
                                   "field": exc.field}}, correlation_id
        except Exception as exc:  # never leak internals
            return 500, {"error": {"code": "internal_error",
                                   "message": "Internal error: %s" % type(exc).__name__}}, \
                correlation_id

    def _pagination(self, query):
        try:
            limit = min(200, max(1, int(query.get("limit", ["50"])[0])))
            offset = max(0, int(query.get("offset", ["0"])[0]))
        except ValueError:
            raise StoreError("validation_error", "limit/offset must be integers")
        return limit, offset

    @staticmethod
    def _page(items, total, limit, offset):
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def _dispatch(self, method, path, query, headers, body, client_ip):
        store = self.store
        data = body if isinstance(body, dict) else {}
        seg = [s for s in path.split("/") if s]

        if path in ("/health", "/v1/health") and method == "GET":
            return 200, {"status": "ok", "service": "treatyourai-platform",
                         "version": __version__, "maturity": MATURITY,
                         "time": protocol.utcnow_iso()}
        if path == "/v1/openapi.json" and method == "GET":
            return 200, OPENAPI
        if path == "/v1/plans" and method == "GET":
            return 200, {"items": [{"id": k, **v} for k, v in
                                   self.config.plans.items()],
                         "note": "Configurable pricing hypotheses. Not published "
                                 "pricing; billing is not enabled in this beta."}

        # Auth endpoints (rate limited by IP)
        if seg[:2] == ["v1", "auth"]:
            if not self.limiter.allow("auth:" + client_ip,
                                      self.config.auth_rate_limit_per_minute):
                raise StoreError("rate_limited", "Too many auth attempts", 429)
            if seg == ["v1", "auth", "register"] and method == "POST":
                email = _clean_str(data, "email", 254, required=True)
                if not EMAIL_RE.match(email):
                    raise StoreError("validation_error", "email is not valid")
                password = data.get("password") or ""
                if not isinstance(password, str) or len(password) < 10:
                    raise StoreError("validation_error",
                                     "password must be at least 10 characters")
                user, org, token = store.register_user(
                    email, password,
                    _clean_str(data, "display_name", 120),
                    _clean_str(data, "organization_name", 120))
                return 201, {"user": user, "organization": org, "token": token}
            if seg == ["v1", "auth", "login"] and method == "POST":
                user, token = store.authenticate_user(
                    _clean_str(data, "email", 254, required=True),
                    data.get("password") or "")
                return 200, {"token": token, "user": user,
                             "organizations": store.memberships_for_user(user["id"])}
            if seg == ["v1", "auth", "logout"] and method == "POST":
                auth = headers.get("Authorization", "")
                if auth.startswith("Bearer "):
                    store.revoke_session(auth[7:].strip())
                return 200, {"ok": True}
            if seg == ["v1", "auth", "me"] and method == "GET":
                p = self.principal(headers)
                if p["kind"] != "user":
                    raise StoreError("forbidden", "API keys have no user profile", 403)
                return 200, {"user": p["user"],
                             "organizations": p["memberships"],
                             "current_organization_id": p["organization_id"],
                             "role": p["role"]}
            raise StoreError("not_found", "Route not found", 404)

        if not seg or seg[0] != "v1":
            raise StoreError("not_found", "Route not found", 404)

        p = self.principal(headers)
        org_id = p["organization_id"]
        actor = p["actor"]
        if not self.limiter.allow("principal:" + actor,
                                  self.config.rate_limit_per_minute):
            raise StoreError("rate_limited", "Rate limit exceeded", 429)
        # Meter API usage; usage/plans reads stay available at quota.
        if seg[1] not in ("usage",):
            store.check_api_quota(org_id)
        store.bump_usage(org_id, api_requests=1)
        limit, offset = self._pagination(query)
        rest = seg[1:]

        # Organizations
        if rest == ["organizations"]:
            if method == "GET":
                if p["kind"] == "user":
                    return 200, {"items": p["memberships"]}
                org = store.get_organization(org_id)
                return 200, {"items": [{**org, "role": p["role"]}]}
            if method == "POST":
                if p["kind"] != "user":
                    raise StoreError("forbidden", "API keys cannot create organizations",
                                     403)
                org = store.create_organization(
                    _clean_str(data, "name", 120, required=True))
                store.add_member(org["id"], p["user"]["id"], "owner")
                store.audit(org["id"], actor, "organization.created", "organization",
                            org["id"])
                return 201, org
        if len(rest) >= 2 and rest[0] == "organizations":
            target_org = rest[1]
            if p["kind"] == "user":
                member = store.membership(target_org, p["user"]["id"])
                if not member:
                    raise StoreError("not_found", "Organization not found", 404)
                target_role = member["role"]
            else:
                if target_org != org_id:
                    raise StoreError("not_found", "Organization not found", 404)
                target_role = p["role"]
            if len(rest) == 2 and method == "GET":
                org = store.get_organization(target_org)
                return 200, {**org, "role": target_role}
            if rest[2:] == ["members"]:
                if method == "GET":
                    return 200, {"items": store.list_members(target_org)}
                if method == "POST":
                    if ROLE_RANK[target_role] < ROLE_RANK["admin"]:
                        raise StoreError("forbidden", "Requires admin role", 403)
                    return 201, store.add_member_by_email(
                        target_org, _clean_str(data, "email", 254, required=True),
                        _clean_str(data, "role", 20, default="member"), actor)
            if len(rest) == 4 and rest[2] == "members":
                if ROLE_RANK[target_role] < ROLE_RANK["admin"]:
                    raise StoreError("forbidden", "Requires admin role", 403)
                if method == "PATCH":
                    store.set_member_role(target_org, rest[3],
                                          _clean_str(data, "role", 20, required=True),
                                          actor)
                    return 200, {"ok": True}
                if method == "DELETE":
                    store.remove_member(target_org, rest[3], actor)
                    return 200, {"ok": True}
            raise StoreError("not_found", "Route not found", 404)

        if rest == ["usage"] and method == "GET":
            return 200, store.usage(org_id)

        # Agents
        if rest == ["agents"]:
            if method == "GET":
                items, total = store.list_agents(
                    org_id, status=query.get("status", [None])[0],
                    limit=limit, offset=offset)
                return 200, self._page(items, total, limit, offset)
            if method == "POST":
                self.require_role(p, "member")
                agent = store.create_agent(org_id, {
                    "name": _clean_str(data, "name", 120, required=True),
                    "description": _clean_str(data, "description", 1000),
                    "model": _clean_str(data, "model", 120),
                    "provider": _clean_str(data, "provider", 120),
                    "metadata": data.get("metadata") if isinstance(
                        data.get("metadata"), dict) else {},
                }, actor)
                return 201, agent
        if len(rest) >= 2 and rest[0] == "agents":
            if len(rest) == 2:
                if method == "GET":
                    return 200, store.get_agent(org_id, rest[1])
                if method == "PATCH":
                    self.require_role(p, "member")
                    clean = {}
                    for f, maxlen in (("name", 120), ("description", 1000),
                                      ("model", 120), ("provider", 120),
                                      ("status", 20)):
                        if f in data:
                            clean[f] = _clean_str(data, f, maxlen)
                    if isinstance(data.get("metadata"), dict):
                        clean["metadata"] = data["metadata"]
                    return 200, store.update_agent(org_id, rest[1], clean, actor)
            if rest[2:] == ["history"] and method == "GET":
                items, total = store.agent_history(org_id, rest[1], limit, offset)
                return 200, self._page(items, total, limit, offset)
            raise StoreError("not_found", "Route not found", 404)

        # Events
        if rest == ["events"]:
            if method == "GET":
                items, total = store.list_events(
                    org_id, event_type=query.get("event_type", [None])[0],
                    agent_id=query.get("agent_id", [None])[0],
                    limit=limit, offset=offset)
                return 200, self._page(items, total, limit, offset)
            if method == "POST":
                self.require_role(p, "member")
                event, replay = store.submit_event(
                    org_id, data, actor,
                    idempotency_key=headers.get("Idempotency-Key"))
                return (200 if replay else 201), {**event,
                                                  "idempotent_replay": replay}
        if len(rest) == 2 and rest[0] == "events" and method == "GET":
            return 200, store.get_event(org_id, rest[1])

        # Feedback
        if rest == ["feedback"]:
            if method == "GET":
                items, total = store.list_feedback(
                    org_id, agent_id=query.get("agent_id", [None])[0],
                    kind=query.get("kind", [None])[0], limit=limit, offset=offset)
                return 200, self._page(items, total, limit, offset)
            if method == "POST":
                self.require_role(p, "member")
                kind = _clean_str(data, "kind", 20, required=True)
                if kind not in protocol.FEEDBACK_KINDS:
                    raise StoreError("validation_error",
                                     "kind must be one of %s"
                                     % ", ".join(protocol.FEEDBACK_KINDS))
                score = data.get("score")
                if score is not None and not isinstance(score, (int, float)):
                    raise StoreError("validation_error", "score must be a number")
                return 201, store.create_feedback(org_id, {
                    "agent_id": _clean_str(data, "agent_id", 64, required=True),
                    "task_id": _clean_str(data, "task_id", 128) or None,
                    "kind": kind,
                    "category": _clean_str(data, "category", 80),
                    "message": _clean_str(data, "message", 2000),
                    "score": score,
                }, actor)

        # Evaluations
        if rest == ["evaluations"]:
            if method == "GET":
                items, total = store.list_evaluations(
                    org_id, agent_id=query.get("agent_id", [None])[0],
                    limit=limit, offset=offset)
                return 200, self._page(items, total, limit, offset)
            if method == "POST":
                self.require_role(p, "member")
                evaluator_type = _clean_str(data, "evaluator_type", 20,
                                            default="human")
                if evaluator_type not in protocol.EVALUATOR_TYPES:
                    raise StoreError("validation_error",
                                     "evaluator_type must be human or automated")
                criteria = data.get("criteria")
                if not isinstance(criteria, list) or not criteria:
                    raise StoreError("validation_error",
                                     "criteria must be a non-empty list")
                for c in criteria:
                    if not isinstance(c, dict) or "name" not in c or "score" not in c:
                        raise StoreError("validation_error",
                                         "each criterion needs name and score")
                return 201, store.create_evaluation(org_id, {
                    "agent_id": _clean_str(data, "agent_id", 64, required=True),
                    "task_id": _clean_str(data, "task_id", 128) or None,
                    "evaluator_type": evaluator_type, "criteria": criteria,
                    "notes": _clean_str(data, "notes", 2000),
                }, actor)

        # Rewards
        if rest == ["rewards"]:
            if method == "GET":
                items = store.list_rewards(org_id)
                return 200, self._page(items, len(items), limit, offset)
            if method == "POST":
                self.require_role(p, "admin")
                return 201, store.create_reward(org_id, {
                    "name": _clean_str(data, "name", 120, required=True),
                    "art": _clean_str(data, "art", 8000, required=True),
                    "tags": _clean_str(data, "tags", 200),
                    "category": _clean_str(data, "category", 60, default="custom"),
                }, actor)
        if len(rest) == 2 and rest[0] == "rewards" and method == "GET":
            return 200, store.get_reward(org_id, rest[1])

        # Recognition
        if rest == ["recognition"]:
            if method == "GET":
                items, total = store.list_recognition(
                    org_id, agent_id=query.get("agent_id", [None])[0],
                    status=query.get("status", [None])[0],
                    limit=limit, offset=offset)
                return 200, self._page(items, total, limit, offset)
            if method == "POST":
                self.require_role(p, "member")
                return 201, store.issue_recognition(org_id, {
                    "agent_id": _clean_str(data, "agent_id", 64, required=True),
                    "reward_id": _clean_str(data, "reward_id", 80, required=True),
                    "level": _clean_str(data, "level", 20, default="+1"),
                    "message": _clean_str(data, "message", 500),
                    "reason": _clean_str(data, "reason", 500),
                    "task_id": _clean_str(data, "task_id", 128) or None,
                }, actor)
        if len(rest) == 3 and rest[0] == "recognition" and rest[2] == "revoke" \
                and method == "POST":
            self.require_role(p, "admin")
            return 200, store.revoke_recognition(
                org_id, rest[1], _clean_str(data, "reason", 500), actor)

        # Analytics / audit / api keys
        if rest == ["analytics", "performance"] and method == "GET":
            return 200, store.analytics(org_id)
        if rest == ["audit"] and method == "GET":
            self.require_role(p, "admin")
            items, total = store.list_audit(org_id, limit, offset)
            return 200, self._page(items, total, limit, offset)
        if rest == ["audit", "verify"] and method == "GET":
            self.require_role(p, "admin")
            return 200, store.verify_audit(org_id)
        if rest == ["api-keys"]:
            self.require_role(p, "admin")
            if method == "GET":
                items = store.list_api_keys(org_id)
                return 200, self._page(items, len(items), limit, offset)
            if method == "POST":
                return 201, store.create_api_key(
                    org_id, _clean_str(data, "name", 120, required=True),
                    _clean_str(data, "role", 20, default="member"), actor)
        if len(rest) >= 2 and rest[0] == "api-keys":
            self.require_role(p, "admin")
            if len(rest) == 2 and method == "DELETE":
                store.revoke_api_key(org_id, rest[1], actor)
                return 200, {"ok": True}
            if rest[2:] == ["rotate"] and method == "POST":
                return 201, store.rotate_api_key(org_id, rest[1], actor)
            raise StoreError("not_found", "Route not found", 404)

        raise StoreError("not_found", "Route not found", 404)


def make_handler(api):
    dashboard_dir = api.config.dashboard_dir or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dashboard")
    static_files = {"/": "index.html", "/index.html": "index.html",
                    "/app.js": "app.js", "/styles.css": "styles.css"}
    content_types = {".html": "text/html; charset=utf-8",
                     ".js": "text/javascript; charset=utf-8",
                     ".css": "text/css; charset=utf-8"}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass  # structured logging hook: keep stdout clean by default

        def _send(self, status, body_bytes, content_type, correlation_id=None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body_bytes)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            if correlation_id:
                self.send_header("X-Correlation-Id", correlation_id)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body_bytes)

        def _handle(self, method):
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"
            if method == "GET" and path in static_files:
                file_path = os.path.join(dashboard_dir, static_files[path])
                if os.path.isfile(file_path):
                    with open(file_path, "rb") as fh:
                        content = fh.read()
                    ext = os.path.splitext(file_path)[1]
                    self._send(200, content, content_types.get(ext, "text/plain"))
                    return
                self._send(404, b'{"error":{"code":"not_found","message":'
                                b'"dashboard not installed"}}', "application/json")
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > api.config.max_body_bytes:
                self._send(413, b'{"error":{"code":"too_large","message":'
                                b'"request body too large"}}', "application/json")
                return
            raw = self.rfile.read(length) if length else b""
            body = {}
            if raw:
                try:
                    body = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    self._send(400, b'{"error":{"code":"bad_json","message":'
                                    b'"request body must be JSON"}}',
                               "application/json")
                    return
            headers = {k: v for k, v in self.headers.items()}
            status, payload, correlation_id = api.handle(
                method, path, parse_qs(parsed.query), headers, body,
                self.client_address[0])
            if isinstance(payload, dict) and "error" in payload:
                payload = {**payload, "correlation_id": correlation_id}
            self._send(status, json.dumps(payload).encode("utf-8"),
                       "application/json", correlation_id)

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def do_PATCH(self):
            self._handle("PATCH")

        def do_DELETE(self):
            self._handle("DELETE")

    return Handler


def serve(config):
    api = Api(config)
    server = ThreadingHTTPServer((config.host, config.port), make_handler(api))
    server.daemon_threads = True
    return server, api
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
