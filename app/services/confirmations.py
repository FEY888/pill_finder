from sqlmodel import Session

from app.models import Confirmation


def save_confirmation(session: Session, confirmation: Confirmation) -> Confirmation:
    session.add(confirmation)
    session.commit()
    session.refresh(confirmation)
    return confirmation
