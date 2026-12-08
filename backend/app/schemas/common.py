from datetime import datetime
from typing import Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class DemoMeta(BaseModel):
    is_demo_data: bool = True
    disclaimer: str = (
        "DEMO DATA ONLY — Synthetic healthcare supply-chain demonstration dataset. "
        "Not real hospital data or clinical validation."
    )
    reference_date: str = "2026-12-06"


class HealthResponse(BaseModel):
    status: str = "ok"
    app_name: str
    version: str
    environment: str
    repository_mode: str = "in-memory-seeded-demo"
    timestamp: datetime
    demo_meta: DemoMeta = Field(default_factory=DemoMeta)


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    data: T
    message: Optional[str] = None
    demo_meta: DemoMeta = Field(default_factory=DemoMeta)


class PaginatedResponse(BaseModel, Generic[T]):
    success: bool = True
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    demo_meta: DemoMeta = Field(default_factory=DemoMeta)
