from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.database import get_db
from app.models import Event, Booking, BookingStatus
from app.schemas import (
    EventCreate,
    EventResponse,
    BookTicketRequest,
    BookTicketResponse,
    CancelTicketRequest,
    CancelTicketResponse,
    ErrorResponse,
)

router = APIRouter(prefix="/api/v1", tags=["events"])


@router.post("/events", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(event: EventCreate, db: Session = Depends(get_db)):
    """
    Initialize an event with a specific number of available tickets.
    """
    db_event = Event(
        name=event.name,
        total_tickets=event.total_tickets,
        available_tickets=event.total_tickets,
    )
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    return EventResponse(
        id=db_event.id,
        name=db_event.name,
        total_tickets=db_event.total_tickets,
        available_tickets=db_event.available_tickets,
        created_at=db_event.created_at,
    )


@router.post("/bookings", response_model=BookTicketResponse, status_code=status.HTTP_201_CREATED)
def book_ticket(booking_request: BookTicketRequest, db: Session = Depends(get_db)):
    """
    Book tickets for an event.
    
    Constraints:
    - Tickets must be available
    - User cannot book more than 2 tickets for the same event (total across all bookings)
    - Handles concurrency safely using database transactions and row-level locking
    """
    # Start a transaction with proper isolation
    try:
        # Use SELECT FOR UPDATE to lock the event row for this transaction
        # This prevents race conditions when multiple requests try to book the last tickets
        event = db.execute(
            select(Event).where(Event.id == booking_request.event_id).with_for_update()
        ).scalar_one_or_none()

        if not event:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Event with id {booking_request.event_id} not found",
            )

        # Check if user already has active bookings for this event
        existing_bookings = db.execute(
            select(Booking)
            .where(
                Booking.event_id == booking_request.event_id,
                Booking.user_id == booking_request.user_id,
                Booking.status == BookingStatus.ACTIVE,
            )
        ).scalars().all()

        total_user_tickets = sum(booking.tickets_count for booking in existing_bookings)
        requested_tickets = booking_request.tickets_count

        # Check constraint: user cannot book more than 2 tickets total for the same event
        if total_user_tickets + requested_tickets > 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User cannot book more than 2 tickets for the same event. "
                       f"Currently booked: {total_user_tickets}, requested: {requested_tickets}",
            )

        # Check if enough tickets are available
        if event.available_tickets < requested_tickets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Not enough tickets available. Available: {event.available_tickets}, "
                       f"Requested: {requested_tickets}",
            )

        # Create the booking
        booking = Booking(
            event_id=booking_request.event_id,
            user_id=booking_request.user_id,
            tickets_count=requested_tickets,
            status=BookingStatus.ACTIVE,
        )
        db.add(booking)

        # Decrease available tickets
        event.available_tickets -= requested_tickets

        # Commit the transaction
        db.commit()
        db.refresh(booking)

        return BookTicketResponse(
            booking_id=booking.id,
            event_id=booking.event_id,
            user_id=booking.user_id,
            tickets_count=booking.tickets_count,
            message=f"Successfully booked {requested_tickets} ticket(s) for event '{event.name}'",
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        db.rollback()
        raise
    except Exception as e:
        # Rollback on any other error
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while booking tickets: {str(e)}",
        )


@router.post("/bookings/cancel", response_model=CancelTicketResponse)
def cancel_ticket(cancel_request: CancelTicketRequest, db: Session = Depends(get_db)):
    """
    Cancel a booking and return tickets to the available pool.
    """
    try:
        # Lock the booking row to prevent concurrent cancellation
        booking = db.execute(
            select(Booking)
            .where(Booking.id == cancel_request.booking_id)
            .with_for_update()
        ).scalar_one_or_none()

        if not booking:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Booking with id {cancel_request.booking_id} not found",
            )

        # Verify the user owns this booking
        if booking.user_id != cancel_request.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to cancel this booking",
            )

        # Check if already cancelled
        if booking.status == BookingStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This booking has already been cancelled",
            )

        # Lock the event row to update available tickets atomically
        event = db.execute(
            select(Event).where(Event.id == booking.event_id).with_for_update()
        ).scalar_one()

        # Update booking status
        booking.status = BookingStatus.CANCELLED

        # Return tickets to available pool
        event.available_tickets += booking.tickets_count

        # Commit the transaction
        db.commit()

        return CancelTicketResponse(
            booking_id=booking.id,
            message=f"Successfully cancelled booking. {booking.tickets_count} ticket(s) returned to pool.",
        )

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while cancelling the booking: {str(e)}",
        )


@router.get("/events/{event_id}", response_model=EventResponse)
def get_event(event_id: int, db: Session = Depends(get_db)):
    """
    Get event details by ID.
    """
    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Event with id {event_id} not found",
        )
    return EventResponse(
        id=event.id,
        name=event.name,
        total_tickets=event.total_tickets,
        available_tickets=event.available_tickets,
        created_at=event.created_at,
    )

