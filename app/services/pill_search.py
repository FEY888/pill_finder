from sqlmodel import Session, func, or_, select

from app.models import Pill

LOGO_WORD = "마크"
SIMILAR_LETTERS = [("C", "G"), ("1", "7"), ("R", "1"), ("P", "F"), ("O", "0")]
MAX_CANDIDATES = 10
SPLIT_LINE_WORD = "분할선"
DOT = "."


def clean_text(text: str) -> str:
    # 약사가 친 대소문자 그대로여야 정확히 같은 약을 1등으로 올릴 수 있다!
    return text.replace(SPLIT_LINE_WORD, "").replace(" ", "")


def clean_column(column):
    # 식약처 각인 칸에는 분할선이 글자로, 띄어쓰기가 제각각으로 들어있어서 검색어와 같은 규칙으로 맞춘다.
    without_split = func.replace(column, SPLIT_LINE_WORD, "")
    without_space = func.replace(without_split, " ", "")
    without_dot = func.replace(without_space, DOT, "")
    without_logo = func.replace(without_dot, LOGO_WORD, "")
    return func.upper(without_logo)


# 같은 약인지 비교 할 때 점과 대소문자를 무시한다. (D.W와 dw를 같게)
def make_key(text: str) -> str:
    return clean_text(text).replace(DOT, "").upper()


# 각인에서 헷갈리는 글자 하나만 짝으로 바꾼 글자들을 만든다(CODEX → GODEX, C0DEX)
def similar_keys(key: str) -> list[str]:
    results = []
    for index, letter in enumerate(key):
        for first, second in SIMILAR_LETTERS:
            if letter == first:
                results.append(key[:index] + second + key[index + 1 :])
            elif letter == second:
                results.append(key[:index] + first + key[index + 1 :])

    return results


# 약사가 입력한 각인이랑 실제 약의 각인이랑 같은지 다른지 확인
def has_exact_case(pill: Pill, typed: str) -> bool:
    if not typed:
        return False

    for imprint in [pill.print_front, pill.print_back]:
        if imprint and clean_text(imprint) == typed:
            return True
    return False


# 캡슐은 "노랑, 투명" 처럼 한 칸에 두 색이 들어있어서 쉼표로 + 공백으로 split한다.
def has_color(pill: Pill, color: str) -> bool:
    if not color:
        return False

    for colors in [pill.color_class1, pill.color_class2]:
        if colors and color in colors.split(", "):
            return True
    return False


def has_shape(pill: Pill, shape: str | None) -> bool:
    if not shape:
        return False
    return pill.drug_shape == shape


# 앞면 뒷면 중 어느 곳을 먼저 찍었는지 모르므로 두 순서를 비교한다
def has_both_imprints(pill: Pill, typed: str, second_typed: str) -> bool:
    first = make_key(typed)
    second = make_key(second_typed)
    if not first or not second:
        return False

    front = make_key(pill.print_front or "").replace(LOGO_WORD, "")
    back = make_key(pill.print_back or "").replace(LOGO_WORD, "")

    is_same_order = front == first and back == second
    is_swapped = front == second and back == first
    return is_same_order or is_swapped


def has_logo_side(pill: Pill, typed: str, second_typed: str) -> bool:
    # 한 면만 찍었을 경우 반대 쪽이 로고인지 알 수 없다.
    first = make_key(typed)
    second = make_key(second_typed)
    if not first or not second:
        return False

    keys = [first, second]
    front = make_key(pill.print_front or "")
    back = make_key(pill.print_back or "")

    if front == LOGO_WORD:
        return back in keys
    if back == LOGO_WORD:
        return front in keys
    return False


# 식약처가 적어 둔 로고의 닮은 글자 목록(mR, m, w)에 AI가 읽은 글자가 있는지 본다.
def is_logo_letter(letters: str | None, key: str) -> bool:
    if not letters:
        return False
    for letter in letters.split(","):
        if make_key(letter) == key:
            return True
    return False


# 사진 두 장 중 하나는 로고 글자(식약처 닮은 글자 목록에 있음), 다른 하나는 반대 면 글자와 맞는지 본다.
def has_logo_letter(pill: Pill, typed: str, second_typed: str) -> bool:
    first = make_key(typed)
    second = make_key(second_typed)
    if not first or not second:
        return False

    front = make_key(pill.print_front or "")
    back = make_key(pill.print_back or "")

    if front == LOGO_WORD:
        letters = pill.mark_code_front_anal
        other = back
    elif back == LOGO_WORD:
        letters = pill.mark_code_back_anal
        other = front
    else:
        return False

    if is_logo_letter(letters=letters, key=first) and other == second:
        return True
    return is_logo_letter(letters=letters, key=second) and other == first


# 식약처는 한 면 글자를 한 칸에 붙여 저장해서(`Wal C49`) AI가 나눠 적은 두 글자를 붙여 비교한다.
def has_joined_imprint(pill: Pill, typed: str, second_typed: str) -> bool:
    first = make_key(typed)
    second = make_key(second_typed)
    if not first or not second:
        return False

    joined = [first + second, second + first]
    front = make_key(pill.print_front or "")
    back = make_key(pill.print_back or "")
    return front in joined or back in joined


# 색, 각인 대소문자 입력, 모양, 로고 등 맞는 단서마다 점수를 더한다. 걸러내지 않아서 색이나 모양을 잘못 읽어도 정답 약이 후보에서 빠지지 않는다.
def score_pill(
    pill: Pill,
    typed: str,
    second_typed: str,
    color: str | None,
    second_color: str | None,
    shape: str | None,
    second_shape: str | None,
) -> int:
    score = 0

    # 앞 뒤 각인이 둘 다 맞는 경우가 로고(마크)인가 하는 추측보다 더 강한 증거라 2점
    if has_both_imprints(pill=pill, typed=typed, second_typed=second_typed):
        score += 2
    if has_joined_imprint(pill=pill, typed=typed, second_typed=second_typed):
        score += 3
    if has_logo_side(pill=pill, typed=typed, second_typed=second_typed):
        score += 1
    if has_exact_case(pill=pill, typed=typed):
        score += 1
    if has_exact_case(pill=pill, typed=second_typed):
        score += 1
    if has_color(pill=pill, color=color) or has_color(pill=pill, color=second_color):
        score += 1
    if has_shape(pill=pill, shape=shape) or has_shape(pill=pill, shape=second_shape):
        score += 1
    return score


# 검색어 목록(분할선·공백·점·마크를 지운 각인) 중 하나라도 약의 앞면이나 뒷면과 같으면 찾는다.
def find_pills(session: Session, keys: list) -> list[Pill]:
    statement = (
        select(Pill)
        .where(
            or_(
                clean_column(Pill.print_front).in_(keys),
                clean_column(Pill.print_back).in_(keys),
            )
        )
        .order_by(Pill.id)
    )
    return list(session.exec(statement).all())


# 로고 면을 AI가 읽었을 때 그 글자가 식약처 로고 닮은 글자 목록에 있는 마크 약을 찾는다.
def find_logo_pills(session: Session, key: str) -> list[Pill]:
    statement = (
        select(Pill)
        .where(
            or_(
                func.upper(Pill.mark_code_front_anal).contains(key),
                func.upper(Pill.mark_code_back_anal).contains(key),
            )
        )
        .order_by(Pill.id)
    )
    results = []
    for pill in session.exec(statement).all():
        front_is_logo = make_key(pill.print_front or "") == LOGO_WORD
        back_is_logo = make_key(pill.print_back or "") == LOGO_WORD
        if (
            front_is_logo
            and is_logo_letter(letters=pill.mark_code_front_anal, key=key)
            or back_is_logo
            and is_logo_letter(letters=pill.mark_code_back_anal, key=key)
        ):
            results.append(pill)
    return results


def search_pills(
    session: Session,
    imprint: str,
    second_imprint: str | None = None,
    color: str | None = None,
    second_color: str | None = None,
    shape: str | None = None,
    second_shape: str | None = None,
) -> list[Pill]:

    typed = clean_text(imprint)
    second_typed = clean_text(second_imprint or "")

    texts = [typed, second_typed]
    if typed and second_typed:
        texts += [typed + second_typed, second_typed + typed]

    # 한 칸에 띄어 쓴 각인(1 L)같이 십자 칸 글자처럼 읽는 순서가 뒤바뀌어도 찾게 한다.
    chunks = imprint.split()
    if len(chunks) == 2:
        texts.append(clean_text(chunks[1] + chunks[0]))

    # 빈 각인으로 찾으면 각인이 "분할선"뿐인 약이 나오므로 글자가 있는 것만 모은다.
    keys = []
    for text in texts:
        key = text.replace(DOT, "").replace(LOGO_WORD, "")
        if key:
            keys.append(func.upper(key))

    if not keys:
        return []

    pills = find_pills(session=session, keys=keys)

    # 식약처 로고 닮은 글자 목록에 있는 마크 약 찾기
    for text in [typed, second_typed]:
        key = make_key(text)
        if not key:
            continue
        for pill in find_logo_pills(session=session, key=key):
            if pill not in pills:
                pills.append(pill)

    # 일치하는 약을 못 찾았을 때
    if not pills:
        changed_keys = []
        for text in texts:
            key = make_key(text).replace(LOGO_WORD, "")
            changed_keys += similar_keys(key=key)

        pills = find_pills(session=session, keys=changed_keys)

    # 정렬한 뒤에 잘라야 정확한 약이 잘려나가는걸 방지할 수 있다.
    ranked = sorted(
        pills,
        key=lambda pill: (
            score_pill(
                pill=pill,
                typed=typed,
                second_typed=second_typed,
                color=color,
                second_color=second_color,
                shape=shape,
                second_shape=second_shape,
            ),
            has_logo_letter(pill=pill, typed=typed, second_typed=second_typed),
        ),
        reverse=True,
    )
    return ranked[:MAX_CANDIDATES]
