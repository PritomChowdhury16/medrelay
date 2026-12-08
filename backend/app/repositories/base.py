from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import numpy as np


class MedRelayRepository(ABC):
    """
    Database-independent repository interface.
    Designed so PostgreSQL/Supabase SQLAlchemy repositories can implement the exact
    same contract in Phase 2 without changing service or route logic.
    """

    @abstractmethod
    def list_facilities(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_facility(self, facility_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def list_medicines(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_medicine(self, medicine_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def list_suppliers(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_supplier(self, supplier_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def list_batches(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def add_batch(self, batch: Dict[str, Any], consumption_series: np.ndarray) -> Dict[str, Any]: ...

    @abstractmethod
    def update_batch(self, batch_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def delete_batch(self, batch_id: str) -> bool: ...

    @abstractmethod
    def get_consumption_series(self, batch_id: str) -> np.ndarray: ...

    @abstractmethod
    def list_proposals(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_proposal(self, proposal_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def save_proposal(self, proposal: Dict[str, Any]) -> Dict[str, Any]: ...

    @abstractmethod
    def list_procurement_plans(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_procurement_plan(self, plan_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def save_procurement_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]: ...

    @abstractmethod
    def list_decisions(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_decision(self, decision_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def save_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]: ...

    @abstractmethod
    def list_audit_logs(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def append_audit_log(self, log: Dict[str, Any]) -> Dict[str, Any]: ...

    @abstractmethod
    def list_notifications(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def mark_notification_read(self, notification_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def mark_all_notifications_read(self) -> None: ...

    # --- Profiles & Auth ---
    @abstractmethod
    def list_profiles(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    def get_profile_by_id(self, user_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def get_profile_by_email(self, email: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def get_profile_by_verification_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def get_profile_by_reset_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    def upsert_supabase_profile(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        auth_provider: str,
        email_verified: bool,
    ) -> Dict[str, Any]: ...

    @abstractmethod
    def create_local_profile(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        verification_token_hash: Optional[str],
        verification_expires_at: Optional[str],
    ) -> Dict[str, Any]: ...

    @abstractmethod
    def update_profile_fields(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]: ...
