"""
Audit trail logging for the Sahayak processing pipeline.

Stores processing steps, results, and verdicts as JSON files
for compliance and traceability.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from config import AUDIT_DIR


class AuditLogger:
    """Manage audit trails for document processing."""

    def __init__(self, audit_dir: str | os.PathLike | None = None) -> None:
        self._dir = str(audit_dir or AUDIT_DIR)
        os.makedirs(self._dir, exist_ok=True)
        self._cache: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # Path helper
    # ------------------------------------------------------------------

    def _path(self, document_id: str) -> str:
        return os.path.join(self._dir, f"{document_id}.json")

    def _load(self, document_id: str) -> dict:
        """Load from cache or disk."""
        if document_id in self._cache:
            return self._cache[document_id]
        path = self._path(document_id)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._cache[document_id] = data
            return data
        return {}

    def _save(self, document_id: str, data: dict) -> None:
        self._cache[document_id] = data
        path = self._path(document_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_audit(self, document_id: str) -> dict:
        """Initialise a new audit record."""
        record = {
            "document_id": document_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "in_progress",
            "steps": [],
            "verdict": None,
            "confidence": None,
        }
        self._save(document_id, record)
        return record

    def log_step(
        self,
        document_id: str,
        step_name: str,
        status: str,
        details: dict | None = None,
        duration_ms: float | None = None,
    ) -> None:
        """Append a processing step to the audit trail."""
        record = self._load(document_id)
        if not record:
            record = self.create_audit(document_id)

        step = {
            "step_name": step_name,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if details:
            step["details"] = details
        if duration_ms is not None:
            step["duration_ms"] = duration_ms

        record.setdefault("steps", []).append(step)
        self._save(document_id, record)

    def finalize(
        self,
        document_id: str,
        result: dict | None = None,
    ) -> None:
        """Mark audit as finalized with verdict and summary."""
        record = self._load(document_id)
        if not record:
            record = self.create_audit(document_id)

        record["status"] = "completed"
        record["completed_at"] = datetime.now(timezone.utc).isoformat()
        if result:
            record["verdict"] = result.get("verdict")
            record["confidence"] = result.get("confidence")
            record["summary"] = result
        self._save(document_id, record)

    def get_audit(self, document_id: str) -> dict | None:
        """Retrieve the full audit trail for a document."""
        record = self._load(document_id)
        return record if record else None

    def list_audits(self) -> list[dict]:
        """List all audit records (summaries only)."""
        audits: list[dict] = []
        try:
            for fname in os.listdir(self._dir):
                if not fname.endswith(".json"):
                    continue
                path = os.path.join(self._dir, fname)
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    audits.append({
                        "document_id": data.get("document_id", fname.replace(".json", "")),
                        "status": data.get("status", "unknown"),
                        "verdict": data.get("verdict"),
                        "created_at": data.get("created_at"),
                        "completed_at": data.get("completed_at"),
                        "steps_count": len(data.get("steps", [])),
                    })
                except (json.JSONDecodeError, OSError):
                    continue
        except OSError:
            pass
        return audits
