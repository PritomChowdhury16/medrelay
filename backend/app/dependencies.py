from functools import lru_cache
from app.config import get_settings
from app.db.seed_db import seed_database
from app.db.session import get_engine
from app.repositories.base import MedRelayRepository
from app.repositories.demo_repository import SeededDemoRepository
from app.repositories.sqlalchemy_repository import SqlAlchemyRepository
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.expiry_service import ExpiryService
from app.services.forecasting_service import ForecastingService
from app.services.inventory_service import InventoryService
from app.services.procurement_service import ProcurementService
from app.services.redistribution_service import RedistributionService
from app.services.simulation_service import SimulationService
from app.services.stockout_service import StockoutService


@lru_cache
def get_repository() -> MedRelayRepository:
    settings = get_settings()
    if settings.use_database_repository:
        return SqlAlchemyRepository(get_engine())
    return SeededDemoRepository()


def reset_repository() -> MedRelayRepository:
    settings = get_settings()
    if settings.use_database_repository:
        seed_database(get_engine(), reset=True, seed=settings.SYNTHETIC_RANDOM_SEED)
    get_repository.cache_clear()
    return get_repository()


def get_audit_service() -> AuditService:
    return AuditService(get_repository())


def get_auth_service() -> AuthService:
    repo = get_repository()
    return AuthService(repo, AuditService(repo))


def get_inventory_service() -> InventoryService:
    repo = get_repository()
    return InventoryService(repo, AuditService(repo))


def get_stockout_service() -> StockoutService:
    repo = get_repository()
    return StockoutService(repo, ForecastingService(repo))


def get_expiry_service() -> ExpiryService:
    return ExpiryService(get_repository())


def get_redistribution_service() -> RedistributionService:
    repo = get_repository()
    return RedistributionService(repo, AuditService(repo))


def get_procurement_service() -> ProcurementService:
    repo = get_repository()
    return ProcurementService(repo, AuditService(repo))


def get_simulation_service() -> SimulationService:
    repo = get_repository()
    return SimulationService(repo, AuditService(repo))
