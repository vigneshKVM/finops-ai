from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class MatchResultResponse(BaseModel):
    id: str
    match_status: str
    match_type: str
    amount_difference: Optional[float]
    ai_explanation: Optional[str]
    invoice_number: Optional[str]
    vendor_name: Optional[str]
    total_amount: Optional[float]
    po_number: Optional[str]
    reviewed_at: Optional[datetime]
    resolution_note: Optional[str]
    created_at: datetime


class ResolveMatchRequest(BaseModel):
    resolution_note: str
