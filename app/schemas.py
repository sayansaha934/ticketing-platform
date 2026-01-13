from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from app.models import BookingStatus


class EventCreate(BaseModel):
    name: str = Field(..., description="Name of the event")
    total_tickets: int = Field(..., gt=0, description="Total number of tickets available")


class EventResponse(BaseModel):
    id: int
    name: str
    total_tickets: int
    available_tickets: int
    created_at: datetime

    class Config:
        from_attributes = True


class BookTicketRequest(BaseModel):
    event_id: int = Field(..., description="ID of the event")
    user_id: str = Field(..., description="User ID booking the ticket")
    tickets_count: int = Field(..., ge=1, le=2, description="Number of tickets to book (max 2)")


class BookTicketResponse(BaseModel):
    booking_id: int
    event_id: int
    user_id: str
    tickets_count: int
    message: str

    class Config:
        from_attributes = True


class CancelTicketRequest(BaseModel):
    booking_id: int = Field(..., description="ID of the booking to cancel")
    user_id: str = Field(..., description="User ID who made the booking")


class CancelTicketResponse(BaseModel):
    booking_id: int
    message: str

    class Config:
        from_attributes = True


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None

