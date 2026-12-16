from sqlmodel import Session, or_, select

from app.models import Pill

MAX_CANDIDATES = 5


def search_pills(session: Session, imprint: str) -> list[Pill]:
    statement = (
        select(Pill)
        .where(or_(Pill.print_front == imprint, Pill.print_back == imprint))
        .limit(MAX_CANDIDATES)
    )
    return list(session.exec(statement).all())
