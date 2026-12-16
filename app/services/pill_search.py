from sqlmodel import Session, func, or_, select

from app.models import Pill

MAX_CANDIDATES = 5


def search_pills(session: Session, imprint: str) -> list[Pill]:
    key = imprint.replace(" ", "").upper()

    statement = (
        select(Pill)
        .where(
            or_(
                func.upper(func.replace(Pill.print_front, " ", "")) == key,
                func.upper(func.replace(Pill.print_back, " ", "")) == key,
            )
        )
        .limit(MAX_CANDIDATES)
    )
    return list(session.exec(statement).all())
