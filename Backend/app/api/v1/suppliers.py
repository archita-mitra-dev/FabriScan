"""Maruti FabriScan - Supplier API Endpoints.
"""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.repositories.supplier import SupplierRepository
from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierResponse
from app.core.exceptions import EntityNotFoundException, FabriScanException
from app.core.security import require_supervisor, AuthenticatedUser

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.get("", response_model=List[SupplierResponse], summary="List all material coil / subassembly vendors")
async def list_suppliers(db: AsyncSession = Depends(get_db)):
    repo = SupplierRepository(db)
    suppliers = await repo.list_all()
    return [SupplierResponse.model_validate(s) for s in suppliers]


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED, summary="Register new vendor")
async def create_supplier(
    payload: SupplierCreate,
    current_user: AuthenticatedUser = Depends(require_supervisor),
    db: AsyncSession = Depends(get_db)
):
    repo = SupplierRepository(db)
    existing = await repo.get_by_code(payload.supplier_code)
    if existing:
        raise FabriScanException(f"Supplier '{payload.supplier_code}' already exists", "SUPPLIER_EXISTS", 409)

    supp = Supplier(
        supplier_code=payload.supplier_code,
        supplier_name=payload.supplier_name,
        contact_email=payload.contact_email,
        is_active=payload.is_active
    )
    created = await repo.create(supp)
    return SupplierResponse.model_validate(created)


@router.get("/{supplier_code}", response_model=SupplierResponse, summary="Get supplier master details")
async def get_supplier(supplier_code: str, db: AsyncSession = Depends(get_db)):
    repo = SupplierRepository(db)
    supp = await repo.get_by_code(supplier_code)
    if not supp:
        raise EntityNotFoundException(f"Supplier '{supplier_code}' not found", "Supplier", supplier_code)
    return SupplierResponse.model_validate(supp)
