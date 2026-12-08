from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from app.core.logging import logger
from app.core.security import sanitize_text
from app.repositories.base import MedRelayRepository


class AuditService:
    def __init__(self, repo: MedRelayRepository) -> None:
        self._repo = repo

    def record_event(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str,
        user_role: str,
        actor_name: str,
        affected_facility: str,
        related_medicine: str,
        previous_state: str,
        new_state: str,
        decision_reason: str,
    ) -> Dict[str, Any]:
        entry = {
            "id": f"AUD-{uuid.uuid4().hex[:6].upper()}",
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "action": sanitize_text(action, 120),
            "entity_type": sanitize_text(entity_type, 60),
            "entity_id": sanitize_text(entity_id, 60),
            "user_role": sanitize_text(user_role, 60),
            "actor_name": sanitize_text(actor_name, 80),
            "affected_facility": sanitize_text(affected_facility, 120),
            "related_medicine": sanitize_text(related_medicine, 120),
            "previous_state": sanitize_text(previous_state, 120),
            "new_state": sanitize_text(new_state, 120),
            "decision_reason": sanitize_text(decision_reason, 300),
            "is_demo_data": True,
        }
        logger.info("AUDIT | %s | %s (%s) | %s -> %s", action, entity_type, entity_id, previous_state, new_state)
        return self._repo.append_audit_log(entry)

    def list_logs(
        self,
        *,
        search: Optional[str] = None,
        user_role: Optional[str] = None,
        entity_type: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        logs = self._repo.list_audit_logs()
        if user_role and user_role != "ALL":
            logs = [l for l in logs if l["user_role"].lower() == user_role.lower()]
        if entity_type and entity_type != "ALL":
            logs = [l for l in logs if l["entity_type"].lower() == entity_type.lower()]
        if search:
            q = search.strip().lower()
            logs = [
                l
                for l in logs
                if q in l["action"].lower()
                or q in l["affected_facility"].lower()
                or q in l["related_medicine"].lower()
                or q in l["decision_reason"].lower()
                or q in l["actor_name"].lower()
            ]
        return logs[:limit]
