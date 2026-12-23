from sqlmodel import Session, select

from app.models import Confirmation

# 약 확정 내역에 한번에 보여 줄 개수
HISTORY_LIMIT = 50


def save_confirmation(session: Session, confirmation: Confirmation) -> Confirmation:
    session.add(confirmation)
    session.commit()
    session.refresh(confirmation)
    return confirmation


def list_confirmations(session: Session, name: str | None = None) -> list[Confirmation]:
    statement = select(Confirmation)
    if name:
        statement = statement.where(Confirmation.item_name.contains(name))

    statement = statement.order_by(Confirmation.id.desc()).limit(HISTORY_LIMIT)
    return list(session.exec(statement).all())


def delete_confirmation(session: Session, confirmation_id: int) -> bool:
    confirmation = session.get(Confirmation, confirmation_id)
    if confirmation is None:
        return False

    session.delete(confirmation)
    session.commit()
    return True
