"""Trace backend (EYWA-421): config, provenance, emitters, local writer.

Design: openspec/changes/eywa-421-trace-backend/design.md §3.1.
Backend off by default; local-file traces always written independently.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

TEXT_ENV_VAR = "SUPERAPP_TRACE_INCLUDE_TEXT"
LEF_CYCLE_ENV = "SUPERAPP_LEF_CYCLE_ID"
LEF_CONFIG_ENV = "SUPERAPP_LEF_CONFIG_VERSION"
_TRUE_VALUES = {"1", "true", "yes"}


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in _TRUE_VALUES
    return bool(value)


def _env_bool(env: Mapping[str, str], name: str) -> tuple[bool, bool]:
    """Return (present, value) for a truthy-parsed env var."""
    if name not in env or env[name] is None or str(env[name]).strip() == "":
        return False, False
    return True, str(env[name]).strip().lower() in _TRUE_VALUES


@dataclass(frozen=True)
class TraceConfig:
    enabled: bool = False
    endpoint: str = "http://localhost:6006"
    include_text: bool = False
    retention_days: int = 90
    export_timeout_s: float = 2.0
    lef_cycle_id: str | None = None
    config_version: str | None = None
    text_inclusion_source: str = "default"  # config | env | default

    @classmethod
    def from_config(cls, cfg: dict | None, *, env: Mapping[str, str] | None = None) -> "TraceConfig":
        env = os.environ if env is None else env
        raw = (cfg or {}).get("trace") or {}
        if not isinstance(raw, dict):
            raw = {}

        include_text = bool(raw.get("include_text", False))
        source = "config" if "include_text" in raw else "default"
        present, env_value = _env_bool(env, TEXT_ENV_VAR)
        if present:
            include_text = env_value
            source = "env"

        def _env_str(name: str, cfg_key: str) -> str | None:
            if env.get(name):
                return str(env[name])
            value = raw.get(cfg_key)
            return str(value) if value else None

        return cls(
            enabled=_parse_bool(raw.get("enabled", False)),
            endpoint=str(raw.get("endpoint") or "http://localhost:6006"),
            include_text=include_text,
            retention_days=int(raw.get("retention_days", 90)),
            export_timeout_s=float(raw.get("export_timeout_s", 2.0)),
            lef_cycle_id=_env_str(LEF_CYCLE_ENV, "lef_cycle_id"),
            config_version=_env_str(LEF_CONFIG_ENV, "config_version"),
            text_inclusion_source=source,
        )


def _git_sha() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5
        )
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    return "unknown"


def _suite_hash(suite_dir: str) -> str:
    h = hashlib.sha256()
    root = Path(suite_dir)
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.is_file():
                h.update(str(path.relative_to(root)).encode())
                h.update(b"\0")
                h.update(path.read_bytes())
                h.update(b"\0")
    return h.hexdigest()


def collect_provenance(suite_dir: str, *, judge_cfg: dict | None = None, n_trials: int) -> dict:
    judge_cfg = judge_cfg or {}
    model = judge_cfg.get("model") or judge_cfg.get("llm_model") or "scripted-only"
    return {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "git_sha": _git_sha(),
        "suite_hash": _suite_hash(suite_dir),
        "models": model,
        "n_trials": int(n_trials),
        "seed": None,
    }


def make_run_id(provenance: dict) -> str:
    digest = hashlib.sha256(json.dumps(provenance, sort_keys=True, default=str).encode()).hexdigest()[:8]
    stamp = re.sub(r"[^0-9]", "", str(provenance.get("started_at", "")))[:14] or "run"
    return f"{stamp}-{digest}"


def _sanitize(value: Any, *, include_text: bool, seen_keys: bool = False) -> Any:
    """Allow-list helper: drop API-key-ish keys and free-text fields unless opted in."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, val in value.items():
            lk = str(key).lower()
            if "api_key" in lk or lk.endswith("_key") and "key" in lk:
                continue
            if not include_text and lk in {"prompt_text", "output_text", "prompt", "output", "form_values", "data"}:
                continue
            out[key] = _sanitize(val, include_text=include_text)
        return out
    if isinstance(value, list):
        return [_sanitize(v, include_text=include_text) for v in value]
    return value


def write_local_trace(
    output_dir: str | Path,
    *,
    report: dict,
    provenance: dict,
    trace_cfg: TraceConfig,
    run_id: str | None = None,
    task_entries: dict | None = None,
) -> Path:
    """Write --output/traces/gate-<run_id>.json from task_entries alone.

    Applies the same privacy gate as the spans: allow-listed fields only,
    form values / prompt-output text only when include_text, no API keys.
    """
    entries = task_entries if task_entries is not None else (report or {}).get("tasks", {})
    rid = run_id or make_run_id(provenance)
    payload = {
        "run_id": rid,
        "provenance": _sanitize(provenance, include_text=trace_cfg.include_text),
        "verdict": (report or {}).get("verdict"),
        "n_trials": (report or {}).get("n_trials"),
        "tasks": _sanitize(entries, include_text=trace_cfg.include_text),
        "trace_backend": {
            "enabled": trace_cfg.enabled,
            "endpoint": trace_cfg.endpoint,
            "text_included": trace_cfg.include_text,
            "text_inclusion_source": trace_cfg.text_inclusion_source,
        },
    }
    dest_dir = Path(output_dir) / "traces"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"gate-{rid}.json"
    dest.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return dest


class TraceEmitter(Protocol):
    def start_run(self, provenance: dict, trace_cfg: TraceConfig) -> None: ...
    def end_run(self) -> None: ...
    def start_task(self, task_name: str) -> None: ...
    def end_task(self, *, outcome: dict, cost: dict | None = None) -> None: ...
    @contextmanager
    def trial_span(self, task_name: str, trial: int): ...  # type: ignore[no-untyped-def]
    def baseline_compare(self, task_name: str, entry: dict) -> None: ...
    def cost_trial(self, task_name: str, trial: int, *, latency_s: float, passed: bool) -> None: ...
    def flush(self, timeout_s: float) -> int: ...
    @property
    def status(self) -> str: ...  # disabled | ok | fallback


class NoOpTraceEmitter:
    def __init__(self, *, status: str = "disabled") -> None:
        self._status = status

    def start_run(self, provenance: dict, trace_cfg: TraceConfig) -> None:
        return None

    def end_run(self) -> None:
        return None

    def start_task(self, task_name: str) -> None:
        return None

    def end_task(self, *, outcome: dict, cost: dict | None = None) -> None:
        return None

    @contextmanager
    def trial_span(self, task_name: str, trial: int):  # type: ignore[no-untyped-def]
        class _Ctx:
            def set_result(self, *, passed: bool, score: float | None, latency_s: float) -> None:
                return None

        yield _Ctx()

    def baseline_compare(self, task_name: str, entry: dict) -> None:
        return None

    def cost_trial(self, task_name: str, trial: int, *, latency_s: float, passed: bool) -> None:
        return None

    def flush(self, timeout_s: float) -> int:
        return 0

    @property
    def status(self) -> str:
        return self._status


class _OtelTrialCtx:
    def __init__(self, span: Any) -> None:
        self._span = span

    def set_result(self, *, passed: bool, score: float | None, latency_s: float) -> None:
        attrs: dict[str, Any] = {
            "trial.passed": bool(passed),
            "trial.latency_s": float(latency_s),
        }
        if score is not None:
            attrs["trial.score"] = float(score)
        try:
            self._span.set_attributes(attrs)
        except Exception:
            pass


def _ctx(span):
    if span is None:
        return None
    from opentelemetry import trace as _t
    return _t.set_span_in_context(span)


class OtelTraceEmitter:
    """Real OTel emitter; exporter injectable (StubOTLPExporter in tests)."""

    def __init__(self, trace_cfg: TraceConfig, *, exporter: Any | None = None) -> None:
        from opentelemetry import trace as otel_trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        self._cfg = trace_cfg
        if exporter is None:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            exporter = OTLPSpanExporter(endpoint=f"{trace_cfg.endpoint.rstrip('/')}/v1/traces")
        self._exporter = exporter
        self._provider = TracerProvider(resource=Resource.create({"service.name": "superApp-gate"}))
        self._processor = BatchSpanProcessor(exporter, schedule_delay_millis=100)
        self._provider.add_span_processor(self._processor)
        self._tracer = otel_trace.get_tracer("superApp-gate", tracer_provider=self._provider)
        self._run_span: Any = None
        self._task_span: Any = None
        self._spans_created = 0
        self._last_error: str | None = None

    @property
    def status(self) -> str:
        if self._last_error:
            return "fallback"
        return "ok"

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def _sync_exporter_error(self) -> None:
        err = getattr(self._exporter, "last_error", None)
        if err:
            self._last_error = str(err)

    def start_run(self, provenance: dict, trace_cfg: TraceConfig) -> None:
        attrs: dict[str, Any] = {
            "run.started_at": str(provenance.get("started_at", "")),
            "run.git_sha": str(provenance.get("git_sha", "")),
            "run.suite_hash": str(provenance.get("suite_hash", "")),
            "run.models": str(provenance.get("models", "")),
            "run.n_trials": int(provenance.get("n_trials", 0)),
            "run.seed": provenance.get("seed"),
            "trace.text_included": bool(trace_cfg.include_text),
            "trace.text_inclusion_source": trace_cfg.text_inclusion_source,
            "trace.endpoint": trace_cfg.endpoint,
            "trace.retention_days": int(trace_cfg.retention_days),
        }
        if trace_cfg.lef_cycle_id:
            attrs["lef.cycle_id"] = trace_cfg.lef_cycle_id
        if trace_cfg.config_version:
            attrs["lef.config_version"] = trace_cfg.config_version
        self._run_span = self._tracer.start_span("gate.run", attributes=attrs)
        self._spans_created += 1

    def end_run(self) -> None:
        if self._run_span is not None:
            try:
                self._run_span.end()
            except Exception:
                pass
            self._run_span = None

    def start_task(self, task_name: str) -> None:
        self._task_span = self._tracer.start_span(
            f"task.{task_name}",
            context=_ctx(self._run_span),
            attributes={"task.name": task_name},
        )
        self._spans_created += 1

    def end_task(self, *, outcome: dict, cost: dict | None = None) -> None:
        if self._task_span is None:
            return
        attrs: dict[str, Any] = {}
        if outcome.get("success_rate") is not None:
            attrs["task.success_rate"] = float(outcome["success_rate"])
        if outcome.get("ci") is not None:
            try:
                attrs["task.ci_low"], attrs["task.ci_high"] = float(outcome["ci"][0]), float(outcome["ci"][1])
            except Exception:
                pass
        if cost:
            for key in ("tokens_in", "tokens_out", "llm_calls", "tool_calls", "latency_s", "estimated_cost_usd"):
                if key in cost:
                    attrs[f"cost.{key}"] = cost[key]
            attrs["cost.n_trials"] = int(cost.get("n_trials", 0))
        try:
            self._task_span.set_attributes(attrs)
        except Exception:
            pass
        try:
            self._task_span.end()
        except Exception:
            pass
        self._task_span = None

    @contextmanager
    def trial_span(self, task_name: str, trial: int):  # type: ignore[no-untyped-def]
        parent = self._task_span if self._task_span is not None else self._run_span
        span = self._tracer.start_span(
            f"trial.{trial}",
            context=_ctx(parent),
            attributes={"trial.index": int(trial), "task.name": task_name},
        )
        self._spans_created += 1
        try:
            yield _OtelTrialCtx(span)
        finally:
            try:
                span.end()
            except Exception:
                pass

    def baseline_compare(self, task_name: str, entry: dict) -> None:
        span = self._tracer.start_span(
            "baseline.compare",
            context=_ctx(self._run_span),
            attributes={
                "task.name": task_name,
                "baseline.verdict": str(entry.get("verdict", "")),
                "baseline.significant": bool(entry.get("significant", False)),
            },
        )
        self._spans_created += 1
        try:
            span.end()
        except Exception:
            pass

    def cost_trial(self, task_name: str, trial: int, *, latency_s: float, passed: bool) -> None:
        span = self._tracer.start_span(
            "cost.trial",
            context=_ctx(self._task_span or self._run_span),
            attributes={"task.name": task_name, "trial.index": int(trial), "trial.passed": bool(passed), "trial.latency_s": float(latency_s)},
        )
        self._spans_created += 1
        try:
            span.end()
        except Exception:
            pass

    def flush(self, timeout_s: float) -> int:
        try:
            self._processor.force_flush(int(timeout_s * 1000))
        except Exception as exc:  # bounded, error-swallowed
            self._last_error = str(exc)
        self._sync_exporter_error()
        exported = getattr(self._exporter, "spans", None)
        if isinstance(exported, list):
            return len(exported)
        return self._spans_created


def create_trace_emitter(trace_cfg: TraceConfig, *, exporter: Any | None = None) -> TraceEmitter:
    """Disabled or missing OTel import -> NoOp; enabled -> Otel emitter."""
    if not trace_cfg.enabled:
        return NoOpTraceEmitter(status="disabled")
    try:
        return OtelTraceEmitter(trace_cfg, exporter=exporter)
    except Exception:
        return NoOpTraceEmitter(status="fallback")
