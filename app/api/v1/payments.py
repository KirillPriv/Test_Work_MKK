from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_api_key
from app.db.session import get_session
from app.schemas.payment import PaymentCreateRequest, PaymentCreateResponse, PaymentDetailResponse
from app.services.payments import create_payment, get_payment_or_404, to_create_response, to_detail_response

router = APIRouter(prefix="/api/v1/payments", tags=["payments"], dependencies=[Depends(verify_api_key)])


@router.post("", response_model=PaymentCreateResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_payment_endpoint(
    request: PaymentCreateRequest,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    if not idempotency_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Idempotency-Key header is required")

    payment, _ = await create_payment(session, request, idempotency_key)
    return to_create_response(payment)


@router.get("/{payment_id}", response_model=PaymentDetailResponse)
async def get_payment_endpoint(
    payment_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> dict:
    payment = await get_payment_or_404(session, payment_id)
    return to_detail_response(payment)

