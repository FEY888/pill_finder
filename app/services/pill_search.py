from sqlmodel import Session, func, or_, select

from app.models import Pill

MAX_CANDIDATES = 5
SPLIT_LINE_WORD = "분할선"


def clean_column(column):
    # 식약처 각인 칸에는 분할선이 글자로, 띄어쓰기가 제각각으로 들어있어서 검색어와 같은 규칙으로 맞춘다.
    without_split = func.replace(column, SPLIT_LINE_WORD, "")
    without_space = func.replace(without_split, " ", "")
    return func.upper(without_space)


def search_pills(session: Session, imprint: str) -> list[Pill]:
    key = imprint.replace(SPLIT_LINE_WORD, "").replace(" ", "").upper()
    if not key:
        return []

    statement = (
        select(Pill)
        .where(
            or_(
                clean_column(Pill.print_front) == key,
                clean_column(Pill.print_back) == key,
            )
        )
        .limit(MAX_CANDIDATES)
    )
    return list(session.exec(statement).all())
