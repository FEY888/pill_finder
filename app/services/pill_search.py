from sqlmodel import Session, func, or_, select

from app.models import Pill

MAX_CANDIDATES = 5
SPLIT_LINE_WORD = "분할선"


def clean_text(text: str) -> str:
    # 약사가 친 대소문자 그대로여야 정확히 같은 약을 1등으로 올릴 수 있다!
    return text.replace(SPLIT_LINE_WORD, "").replace(" ", "")


def clean_column(column):
    # 식약처 각인 칸에는 분할선이 글자로, 띄어쓰기가 제각각으로 들어있어서 검색어와 같은 규칙으로 맞춘다.
    without_split = func.replace(column, SPLIT_LINE_WORD, "")
    without_space = func.replace(without_split, " ", "")
    return func.upper(without_space)


# 약사가 입력한 각인이랑 실제 약의 각인이랑 같은지 다른지 확인
def has_exact_case(pill: Pill, typed: str) -> bool:
    for imprint in [pill.print_front, pill.print_back]:
        if imprint and clean_text(imprint) == typed:
            return True
    return False


def search_pills(session: Session, imprint: str) -> list[Pill]:
    typed = clean_text(imprint)
    if not typed:
        return []

    key = func.upper(typed)

    statement = (
        select(Pill)
        .where(
            or_(
                clean_column(Pill.print_front) == key,
                clean_column(Pill.print_back) == key,
            )
        )
        .order_by(Pill.id)
    )
    pills = session.exec(statement).all()
    # 정렬한 뒤에 잘라야 정확환 약이 잘려나가는걸 방지할 수 있다.
    ranked = sorted(pills, key=lambda pill: has_exact_case(pill, typed), reverse=True)
    return ranked[:MAX_CANDIDATES]
