"""Trace query store + prune (EYWA-421 design §3.4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol
from urllib.parse import urlparse, urlunparse


def phoenix_base_url(endpoint: str) -> str:
    """Derive Phoenix UI/REST base: host from trace.endpoint, port 6006."""
    parsed = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
    return urlunparse((parsed.scheme or "http", f"{parsed.hostname or 'localhost'}:6006", "", "", "", ""))


@dataclass(frozen=True)
class TrialTraceView:
    task: str
    trial: int
    passed: bool
    score: float | None
    started_at: datetime
    attributes: dict[str, Any] = field(default_factory=dict)
    run_id: str | None = None


@dataclass(frozen=True)
class VerdictView:
    task: str
    verdict: str
    success_rate: float
    started_at: datetime
    cycle_id: str | None = None
    run_id: str | None = None


class TraceStore(Protocol):
    def query_spans(self, *, task: str, since: datetime | None, until: datetime | None, run_id: str | None = None) -> list[TrialTraceView]: ...
    def delete_before(self, cutoff: datetime) -> int: ...
    def query_verdicts(self, *, task: str, since: datetime | None, until: datetime | None, run_id: str | None = None) -> list[VerdictView]: ...


class InMemoryTraceStore:
    """Test store with injectable seeding; no wall-clock dependence."""

    def __init__(self) -> None:
        self._trials: list[TrialTraceView] = []
        self._verdicts: list[VerdictView] = []

    def add_trial(self, view: TrialTraceView) -> None:
        self._trials.append(view)

    def add_verdict(self, view: VerdictView) -> None:
        self._verdicts.append(view)

    @staticmethod
    def _in_range(started_at: datetime, since: datetime | None, until: datetime | None) -> bool:
        if since is not None and started_at < since:
            return False
        if until is not None and started_at > until:
            return False
        return True

    def query_spans(self, *, task: str, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None) -> list[TrialTraceView]:
        return [
            v for v in self._trials
            if v.task == task
            and (run_id is None or v.run_id == run_id)
            and self._in_range(v.started_at, since, until)
        ]

    def query_verdicts(self, *, task: str, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None) -> list[VerdictView]:
        return [
            v for v in self._verdicts
            if v.task == task
            and (run_id is None or v.run_id == run_id)
            and self._in_range(v.started_at, since, until)
        ]

    def delete_before(self, cutoff: datetime) -> int:
        before_t = len(self._trials)
        before_v = len(self._verdicts)
        self._trials = [v for v in self._trials if v.started_at >= cutoff]
        self._verdicts = [v for v in self._verdicts if v.started_at >= cutoff]
        return (before_t - len(self._trials)) + (before_v - len(self._verdicts))


class PhoenixTraceStore:
    """httpx read path against the pinned Phoenix image (port 6006).

    Phoenix REST /v1/traces returns span payloads; this parses the common
    shape defensively — query functions filter by task/time/run_id locally
    so a payload drift degrades to fewer rows, never a crash.
    """

    def __init__(self, endpoint: str = "http://localhost:6006", *, client: Any | None = None) -> None:
        self.base_url = phoenix_base_url(endpoint)
        self._client = client

    def _get(self, path: str, params: dict[str, Any]) -> Any:
        import httpx

        client = self._client or httpx.Client(timeout=2.0)
        resp = client.get(f"{self.base_url}{path}", params=params)
        resp.raise_for_status()
        return resp.json()

    def query_spans(self, *, task: str, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None) -> list[TrialTraceView]:
        params: dict[str, Any] = {"project_name": "superApp-gate"}
        try:
            payload = self._get("/v1/traces", params)
        except Exception:
            return []
        spans = payload.get("data", payload) if isinstance(payload, dict) else payload
        out: list[TrialTraceView] = []
        for item in spans if isinstance(spans, list) else []:
            attrs = item.get("attributes", {}) if isinstance(item, dict) else {}
            if attrs.get("task.name") != task and item.get("name", "").startswith(f"trial.") is False:
                continue
            started = item.get("start_time") or item.get("started_at")
            try:
                started_at = datetime.fromisoformat(str(started).replace("Z", "+00:00")) if started else datetime.now(timezone.utc)
            except Exception:
                started_at = datetime.now(timezone.utc)
            if run_id and attrs.get("run.id") not in (None, run_id):
                continue
            if since and started_at < since:
                continue
            if until and started_at > until:
                continue
            out.append(TrialTraceView(
                task=task,
                trial=int(attrs.get("trial.index", 0)),
                passed=bool(attrs.get("trial.passed", False)),
                score=attrs.get("trial.score"),
                started_at=started_at,
                attributes=dict(attrs),
                run_id=attrs.get("run.id"),
            ))
        return out

    def query_verdicts(self, *, task: str, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None) -> list[VerdictView]:
        # Verdicts are derived from task spans in the store; with no
        # dedicated Phoenix verdict endpoint, read spans and aggregate.
        spans = self.query_spans(task=task, since=since, until=until, run_id=run_id)
        if not spans:
            return []
        passed = sum(1 for s in spans if s.passed)
        return [VerdictView(
            task=task,
            verdict="PASS" if passed == len(spans) else "FAIL",
            success_rate=passed / len(spans) if spans else 0.0,
            started_at=min(s.started_at for s in spans),
            run_id=spans[0].run_id,
        )]

    def delete_before(self, cutoff: datetime) -> int:
        # Phoenix has no native TTL (design risk 1): prune is best-effort via
        # the store's own retention; report 0 rather than assume a route.
        return 0


def _default_store(store: Any | None, endpoint: str | None = None) -> Any:
    if store is not None:
        return store
    from .trace_backend import TraceConfig

    cfg = TraceConfig.from_config({}, env={})
    return PhoenixTraceStore(endpoint or cfg.endpoint)


def query_traces_by_task(task: str, *, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None, store: Any | None = None, endpoint: str | None = None) -> list[TrialTraceView]:
    return _default_store(store, endpoint).query_spans(task=task, since=since, until=until, run_id=run_id)


def query_verdicts(task: str, *, since: datetime | None = None, until: datetime | None = None, run_id: str | None = None, store: Any | None = None, endpoint: str | None = None) -> list[VerdictView]:
    return _default_store(store, endpoint).query_verdicts(task=task, since=since, until=until, run_id=run_id)


def prune_traces(*, retention_days: int, now: datetime | None = None, store: Any | None = None, endpoint: str | None = None) -> int:
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    cutoff = moment - timedelta(days=int(retention_days))
    return _default_store(store, endpoint).delete_before(cutoff)
