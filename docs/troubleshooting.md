# 트러블슈팅 기록

pharm-ax를 만들면서 막혔던 문제와, 원인을 어떻게 찾고 고쳤는지 적은 기록입니다.
"직접 발견"이라고 표시한 건 약국에서 실제 약을 찍어 보거나 코드를 읽다가 제가 먼저 알아챈 문제입니다.

숫자는 대부분 식약처 낱알 데이터 전체를 넣고 돌려 본 시뮬레이션 결과입니다. **AI가 어떻게 읽었다고 가정한 값이라 실제 사진 정확도는 아니고,** 가정한 조건은 문제마다 따로 적었습니다. 실제 사진으로 잰 숫자도 따로 표시했습니다.

문제마다 고친 코드를 짧게 붙였고, 링크는 이 문서를 쓴 시점의 커밋으로 고정해서 나중에 코드가 바뀌어도 그때 코드를 볼 수 있습니다. 길어서 줄인 곳은 `...`로 표시했고, 줄 끝의 짧은 설명 주석 중 일부는 이 문서에서 덧붙인 것입니다.

## 목차

- [데이터](#데이터)
  1. [식약처 API는 각인으로 검색할 수 없었다](#1-식약처-api는-각인으로-검색할-수-없었다)
  2. [각인 안에 "분할선"이라는 글자가 있었다](#2-각인-안에-분할선이라는-글자가-있었다)
  3. [대소문자만 다른 다른 약이 있었다](#3-대소문자만-다른-다른-약이-있었다)
- [AI는 맞게 읽었는데 못 찾은 약](#ai는-맞게-읽었는데-못-찾은-약)
  4. [캡슐 글자를 AI가 둘로 나눠 적었다](#4-캡슐-글자를-ai가-둘로-나눠-적었다)
  5. [로고가 "마크"라는 글자로 저장되어 있었다](#5-로고가-마크라는-글자로-저장되어-있었다)
  6. [사진을 두 장 찍으면 한 장보다 나빴다](#6-사진을-두-장-찍으면-한-장보다-나빴다)
  7. [로고 면만 찍으면 그 약이 아예 안 나왔다](#7-로고-면만-찍으면-그-약이-아예-안-나왔다)
- [AI가 잘못 읽은 경우](#ai가-잘못-읽은-경우)
  8. [숫자 1을 계속 7로 읽었다](#8-숫자-1을-계속-7로-읽었다)
  9. [G를 C로 읽어서 후보가 0개였다](#9-g를-c로-읽어서-후보가-0개였다)
- [코드와 테스트](#코드와-테스트)
  10. [같은 각인이 두 번 채점됐다](#10-같은-각인이-두-번-채점됐다)
  11. [사진을 더 올렸더니 못 찾았다](#11-사진을-더-올렸더니-못-찾았다)
  12. [테스트가 조용히 하나 사라졌다](#12-테스트가-조용히-하나-사라졌다)
  13. [테스트가 실수를 못 잡았다](#13-테스트가-실수를-못-잡았다)
  14. [새로 찾기를 여러 번 눌러야 첫 화면으로 갔다](#14-새로-찾기를-여러-번-눌러야-첫-화면으로-갔다)

---

## 데이터

### 1. 식약처 API는 각인으로 검색할 수 없었다

- **문제:** 처음에는 약사가 각인을 입력하면 식약처 API를 불러서 찾으면 된다고 생각했습니다.
- **원인:** 직접 curl로 불러 보니 검색 조건이 품목명, 업체명, 품목기준코드 정도였고, 각인이나 모양, 색으로는 찾을 수가 없었습니다.
- **해결:** 데이터 전체(약 2만 5천 건, 500건씩 52번 요청)를 내려받아 PostgreSQL에 넣고 직접 검색하기로 했습니다.
  - 받은 건수가 전체 건수와 다르거나, 받는 중에 전체 건수가 바뀌거나, 0건이면 저장하지 않고 멈춥니다.
  - 저장은 "전부 지우고 전부 넣기"를 한 트랜잭션으로 묶어서, 중간에 실패하면 원래 데이터가 그대로 남습니다.
- **결과:** 각인 검색 중에는 식약처를 부르지 않아서, 식약처 서버가 멈춰도 검색은 됩니다. (사진을 읽을 때만 OpenAI를 부릅니다.)
- **배운 점:** API 문서만 보고 설계하지 말고 먼저 직접 불러 봐야 한다는 걸 배웠습니다. 그리고 빈 데이터가 조용히 저장되는 게 제일 무서운 실패라서, 이상하면 일부러 멈추게 했습니다.

**코드** · [scripts/download_pills.py 73~79줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/scripts/download_pills.py#L73-L79)

```python
def save_pills(pills: list[dict]) -> None:
    # 지우기와 넣기를 트랜잭션으로 묶어서 넣다가 실패하면 지우기 전으로 되돌린다.
    with Session(engine) as session:
        session.exec(delete(Pill))
        for pill in pills:
            session.add(Pill(**pill))
        session.commit()
```

### 2. 각인 안에 "분할선"이라는 글자가 있었다

- **문제:** 각인이 `V16`인 약을 `V16`으로 검색했는데 안 나왔습니다.
- **원인:** DB를 열어 보니 식약처가 분할선 위치를 각인 칸에 `V분할선16`처럼 글자로 적어 두고 있었습니다. 세어 보니 전체의 약 18%(2026-12-16 기준 4,508건)가 이랬고, 뒷면이 `분할선` 한 단어뿐인 약도 있었습니다.
- **해결:** 입력값과 DB 값 양쪽에서 "분할선"을 지운 다음 비교하게 했습니다(DB 쪽은 SQL `replace`).
  - 그런데 이렇게 하니 새 문제가 생겼습니다. 한 면만 찍으면 둘째 각인이 빈 값인데, 뒷면이 `분할선`뿐인 약도 지우고 나면 빈 값이라 둘이 같다고 보고 점수를 줘 버렸습니다. 그래서 빈 각인은 아예 비교하지 않게 막았습니다.
- **결과:** 분할선 글자 때문에 빠지던 약이 검색됩니다. 데이터를 다시 받은 뒤(25,562건) 기준으로는 이런 약이 4,514건입니다.
- **배운 점:** 공공데이터에는 사람이 보라고 적은 표기가 섞여 있었습니다. 고치기 전에 몇 건인지 먼저 세어 보니, 지금 바로 고칠지 메모만 해 둘지 정하기가 쉬웠습니다.

**코드** · [app/services/pill_search.py 17~23줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L17-L23)

```python
def clean_column(column):
    # 식약처 각인 칸에는 분할선이 글자로, 띄어쓰기가 제각각으로 들어있어서 검색어와 같은 규칙으로 맞춘다.
    without_split = func.replace(column, SPLIT_LINE_WORD, "")
    without_space = func.replace(without_split, " ", "")
    without_dot = func.replace(without_space, DOT, "")
    without_logo = func.replace(without_dot, LOGO_WORD, "")
    return func.upper(without_logo)
```

### 3. 대소문자만 다른 다른 약이 있었다

- **문제:** `a15`와 `A15`가 서로 다른 약이었습니다. 이렇게 대소문자만 다른 묶음이 86개였습니다.
- **원인:** 대소문자를 구분해서 찾으면 AI가 `a`를 `A`로 잘못 읽었을 때 정답이 아예 빠지고, 무시하면 다른 약과 섞여 버립니다.
- **해결:** 찾을 때는 대소문자를 무시하고, 순위를 매길 때만 "대소문자까지 같으면 +1"을 줬습니다.
- **이어서 생긴 문제 (직접 발견):** 테스트를 쓰다가 "소문자 각인도 있는데?" 하는 생각이 들어서 각인 두 개(`a15` + `M`)로 찾아봤더니, 엉뚱한 `A15`/`M` 약이 정답과 동점이 됐습니다. "둘 중 하나라도 대소문자가 맞으면 +1"로 짜 놔서, `M`만 맞은 오답도 +1을 받은 거였습니다. 각인마다 따로 +1을 주게 바꿨습니다.
- **결과:** 다른 조건이 같으면 대소문자까지 정확히 입력한 약이 위로 올라옵니다.
- **배운 점:** 확실하지 않은 단서는 걸러내지 않고 점수로만 씁니다. 순위가 낮은 건 약사가 내려 보면 되지만, 후보에서 빠지면 찾을 방법이 없기 때문입니다.

**코드** · [app/services/pill_search.py `score_pill` 171~174줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L171-L174)

```python
# 각인마다 따로 채점해서, 한쪽만 맞은 약이 두 쪽 다 맞은 약과 동점이 되지 않게 한다.
if has_exact_case(pill=pill, typed=typed):
    score += 1
if has_exact_case(pill=pill, typed=second_typed):
    score += 1
```

---

## AI는 맞게 읽었는데 못 찾은 약

### 4. 캡슐 글자를 AI가 둘로 나눠 적었다

**직접 발견** (캡슐 데이터를 보다가)

- **문제:** 아세틸캡슐을 찍었더니 AI가 글자를 전부 맞게 읽었는데도 후보에 없었습니다.
- **원인:** 캡슐은 뚜껑(`Wal`)과 몸통(`C49`)에 글자가 따로 있어서 AI가 각인 칸 두 개에 나눠 적습니다. 그런데 식약처는 이걸 한 칸에 `Wal C49`로 붙여서 저장하고 있었습니다. 이렇게 한 칸에 띄어 쓴 캡슐이 3,422건(약 13%)이나 됐습니다.
- **해결:** 각인이 두 개 들어오면 둘을 이어 붙인 글자로도 찾고(순서도 양쪽 다), 한 면과 같으면 점수를 줬습니다.
  - 처음엔 +2점으로 넣었는데, 실제 DB에서 `Hanmi` + `100`으로 찾아보니 `마크`/`100` 약 13개가 똑같이 2점을 받아서 정답과 동점이 됐습니다. 그래서 +3점으로 올렸습니다.
  - 일부러 코드를 망가뜨려 봤더니 "순서 뒤집기"와 "뒷면" 경우는 지켜 주는 테스트가 없었습니다. 경쟁 약을 넣은 테스트를 추가해서 메웠습니다.
- **결과:** 실제 DB에 검색 API(`/search`)로 `Wal` + `C49`, 파랑, 장방형을 넣으면 아세틸캡슐이 1등입니다(README 스크린샷을 만들 때 확인). 고친 뒤 실제 사진으로 다시 찍어 확인하지는 못했습니다.
- **배운 점:** 점수를 감으로 정하지 않고, 실제 데이터에서 정답과 겨루는 약이 몇 개인지 세어 보고 정했습니다.

**코드** · [app/services/pill_search.py 139~149줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L139-L149)

```python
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
```

경쟁 약을 같이 넣은 테스트입니다. `C49`만 있는 약이 이기면 실패합니다. · [tests/test_pill_search.py 362~370줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/tests/test_pill_search.py#L362-L370)

```python
def test_joined_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="C49"))
        session.add(Pill(item_seq="2", print_front="Wal C49"))
        session.commit()

        pills = search_pills(session=session, imprint="Wal", second_imprint="C49")

    assert pills[0].item_seq == "2"
```

### 5. 로고가 "마크"라는 글자로 저장되어 있었다

- **문제:** 한 면은 로고, 다른 면은 숫자 `1`인 오뉴페시아정이 있었습니다. AI가 다 맞게 읽었다고 쳐도 8등밖에 안 됐습니다.
- **원인:** 식약처는 약에 찍힌 로고를 `마크`라는 글자로 적어 둡니다. 그런데 AI는 같은 로고를 `W`, `M`처럼 그때그때 다른 글자로 읽어서, 로고 면은 점수를 하나도 못 받았습니다.
- **해결:** 세 번에 걸쳐 고쳤습니다.
  1. 각인이 두 개 들어왔을 때 한 면이 맞고 다른 면이 `마크`인 약에 +1을 줬습니다. 실제 사진 두 장으로 해 보니 오뉴페시아가 3등까지 올라왔습니다.
  2. 그런데 이 점수 때문에 타이레놀(`500` + `TYLENOL`)이 계산상 1등에서 5등으로 밀렸습니다. "두 각인이 다 맞음" 점수를 +1에서 +2로 올려서 다시 1등으로 돌려놨습니다.
  3. 로고 약끼리 동점일 때는, 반대 면이 맞으면서 식약처가 적어 둔 "이 로고와 닮은 글자" 목록(오뉴페시아는 `mR, m, w, ...`)에 AI가 읽은 글자가 있는 약을 위로 올렸습니다. 이건 점수에 더하지 않고 동점일 때만 씁니다. 점수에 더하면 각인이 진짜로 같은 약을 앞지를 수 있어서입니다.
- **결과:** 반대쪽 면 `1`, 분홍, 팔각형이 맞고 AI가 로고를 `W`나 `MR`로 읽으면 오뉴페시아가 1등입니다(실제 DB). `M`으로 읽으면 진짜 `M` 각인 약이 있어서 2등입니다.
- **배운 점:** 점수 하나를 더하면 다른 약 순위도 같이 움직였습니다. 새 점수를 넣을 때마다 원래 1등이던 약이 밀리지 않았는지 꼭 같이 봅니다.

**코드** · [app/services/pill_search.py `search_pills` 정렬 부분, 가운데 인자는 줄임](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L276-L291)

```python
ranked = sorted(
    pills,
    key=lambda pill: (
        score_pill(...),  # 먼저 점수로
        # 점수가 같을 때만 로고 닮은 글자로 순서를 정한다
        has_logo_letter(pill=pill, typed=typed, second_typed=second_typed),
    ),
    reverse=True,
)
```

### 6. 사진을 두 장 찍으면 한 장보다 나빴다

- **문제:** `마크 ELT`처럼 로고와 글자가 한 칸에 있는 면은 사람도 AI도 `ELT`만 적기 때문에, 이런 면 1,189개(`마크`를 지우면 빈 글자가 되는 면은 뺀 수)가 한 면 검색으로는 하나도 안 나왔습니다. 찾을 때 `마크`를 지우게 고쳤는데, 그 뒤 DB 전체로 돌려 보니 **앞뒤를 다 맞게 읽은 사진 두 장일 때 1등 비율이 17%로 한 장일 때보다 오히려 낮았습니다.**
- **원인:** 이때 테스트 80개는 전부 통과하고 있었습니다. 찾는 부분에서는 `마크`를 지웠는데, 두 면을 비교해서 점수를 주는 부분에서는 안 지워서 `마크ELT`와 `ELT`를 다른 면으로 보고 있었습니다.
- **해결:** 두 면을 비교하는 부분에서도 약 쪽 각인의 `마크`를 지웠습니다.
- **결과:** 반대쪽 면에 글자가 있는 144개 약 기준으로 1등 비율이 17%에서 89%로, 10개 안은 100%가 됐습니다(시뮬레이션).
- **배운 점:** 테스트는 제가 떠올린 경우만 확인해 줍니다. 데이터를 통째로 넣어 보는 시뮬레이션이 테스트로는 못 잡은 버그를 찾아 줬습니다.

**코드** · [app/services/pill_search.py `has_both_imprints` 79~80줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L79-L80)

```python
# 두 면 비교에서도 약 쪽의 `마크`를 지워야 `마크ELT`와 `ELT`가 같은 면이 된다.
front = make_key(pill.print_front or "").replace(LOGO_WORD, "")
back = make_key(pill.print_back or "").replace(LOGO_WORD, "")
```

### 7. 로고 면만 찍으면 그 약이 아예 안 나왔다

**직접 발견** (약국에서 실제 약으로 시험하다가)

- **문제:** 흰색 장방형 약의 로고 면만 찍었더니 AI가 `dw`로 읽었는데, 손으로 `dw`를 쳐도 그 약이 안 나왔습니다.
- **원인:** 식약처는 그 면을 `마크`로만 적어 둬서 글자로는 찾을 수가 없었습니다. 5번에서 쓴 "닮은 글자" 목록은 이미 찾은 후보의 순서만 바꿔 줄 뿐, 후보에 새로 넣어 주지는 않았습니다.
- **해결:** 방법이 두 가지 떠올라서, 만들기 전에 DB로 먼저 비교해 봤습니다(로고만 있는 면 1,770개, 사진 한 장, AI가 로고를 닮은 글자 목록의 첫 글자로 읽고 색·모양은 맞게 읽었다고 가정).

  | 방법 | 정답이 후보 묶음에 들어감 (10개로 자르기 전) | 화면에 보이는 10개 안 | 기존 글자 약을 10위 밖으로 밀어낸 경우 |
  | --- | --- | --- | --- |
  | 후보가 0개일 때만 로고 약 찾기 | 29% | - | - |
  | 항상 로고 약도 같이 찾기 | 100% | 54% | 0건 |

  첫 번째 방법은 `DW`라는 글자 각인 약이 이미 있으면 아예 동작하지 않아서, 두 번째 방법을 골랐습니다. "밀어낸 경우 0건"도 같은 1,770면 시뮬레이션 안에서 센 숫자입니다. 그리고 목록에 `mR`만 있는데 `R`로 찾아도 걸리는 일이 없도록, DB에서 넓게 꺼낸 다음 쉼표로 나눈 항목과 정확히 같은지 한 번 더 확인합니다.
- **결과:** 화면에 보이는 10개 안에 드는 비율이 0%에서 54%가 됐습니다(10개로 자르기 전 후보 묶음에는 100%). 대우제약 로고 약 30개로 따로 재 보니 반대쪽 면까지 찍으면 27개가 1등이어서, 화면에서 반대쪽 면도 찍어 달라고 안내합니다.
- **배운 점:** 방법이 여러 개면 일단 만들지 않고 데이터로 비교부터 했습니다. 좋아지는 비율만 보지 않고, 나빠지는 경우가 있는지도 같이 셌습니다.

**코드** · [app/services/pill_search.py `find_logo_pills` 198~220줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L198-L220)

```python
def find_logo_pills(session: Session, key: str) -> list[Pill]:
    # 1) DB에서 닮은 글자 목록에 이 글자가 들어 있는 약을 넓게 꺼낸다.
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
    # 2) 그 면이 정말 로고이고, 쉼표로 나눈 항목과 정확히 같은 약만 남긴다(`mR`에 `R`이 걸리지 않게).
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
```

---

## AI가 잘못 읽은 경우

### 8. 숫자 1을 계속 7로 읽었다

- **문제:** 오뉴페시아의 숫자 면을 AI가 자꾸 `7`로 읽거나, 아예 못 읽었습니다. 더 큰 모델로 바꿔 봐도 똑같았습니다.
- **원인 1 (`7`로 읽은 경우):** AI에게 보낸 사진을 열어 보니 알약이 사진 폭의 4%(60픽셀) 정도밖에 안 됐고, 35도쯤 기울어 있었습니다. 가까이서 똑바로 다시 찍었더니(약 17%) 맞게 읽었습니다. 그래서 화면에 약 부분만 자르는 기능을 넣었습니다.
- **원인 2 (못 읽은 경우):** 그런데 휴대폰에서 또 실패했습니다. 이번엔 한 번 된 걸로 넘어가지 않고, 같은 사진을 크기와 기울기를 바꿔 가며 지시문 두 개로 20번씩 읽혀 봤습니다(OpenAI 실제 호출 40번). 실패한 건 전부 `7`이 아니라 "못 읽음"이었고, 지시문에 있던 "분할선은 각인으로 적지 않는다" 때문에 `1`을 분할선으로 보고 빼먹는 것 같았습니다.
- **해결:** 지시문에 "숫자 1은 짧은 줄이라 분할선과 헷갈리기 쉽다. 약을 끝에서 끝까지 가로지르는 줄만 분할선이다"를 추가했습니다.
- **결과:** 약 한 알 사진 한 장을 크기·기울기만 바꿔 돌린 실험에서 `1`을 맞게 읽은 횟수가 20번 중 7번에서 20번 모두로 늘었습니다. 원인을 지시문으로 본 건 이 결과를 보고 한 추정입니다.
- **배운 점:** AI가 틀리면 결과보다 AI가 받은 입력부터 들여다봐야 했습니다. 그리고 한 번 된 걸 해결이라고 보지 않고, 같은 조건으로 여러 번 돌려서 비율로 판단하게 됐습니다.
- **아직 못 한 것:** 약 한 개로만 해 본 실험이라, 진짜 분할선을 `1`로 잘못 읽지 않는지는 아직 확인하지 못했습니다.

**코드** · [app/clients/llm.py 지시문 13~15줄, 뒤의 두 문장을 추가함](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/clients/llm.py#L13-L15)

```python
INSTRUCTIONS = (
    ...
    "각인은 보이는 글자를 대소문자까지 그대로 쓰고, 분할선은 각인으로 적지 않는다. "
    "숫자 1은 짧은 줄이라 분할선과 헷갈리기 쉽다. "
    "약을 끝에서 끝까지 가로지르는 줄만 분할선이고, 가운데의 짧은 줄은 글자로 읽는다. "
    ...
)
```

### 9. G를 C로 읽어서 후보가 0개였다

**직접 발견** (약국에서 실제 약으로 시험하다가)

- **문제:** 고덱스캡슐(`GODEX`)을 AI가 `CODEX`로 읽어서 후보가 하나도 안 나왔습니다.
- **원인:** 데이터에 `CODEX`라는 각인은 없습니다. 사진을 보니 둥근 캡슐 옆면이라 `G`의 꺾인 부분이 잘 안 보였던 것 같습니다.
- **해결:** 실제 사진에서 헷갈렸던 글자 짝(`C`/`G`, `1`/`7`, `R`/`1`, `P`/`F`, `O`/`0`)만 표로 만들어 두고, **각인 검색과 로고 글자 검색을 다 해도 0개일 때만** 글자 하나를 바꿔서 다시 찾게 했습니다.
  - 넣기 전에 DB로 먼저 재 봤습니다(각인 14,273종에서 한 글자를 짝 글자로 잘못 읽었다고 가정). 그중 93%가 후보 0개였고, 글자를 바꿔 찾았을 때 후보 수는 중앙값 1개였습니다(5개가 넘는 경우는 2%).
  - 항상 바꿔서 찾지 않은 이유는, 읽은 그대로인 약이 있는데 글자를 바꾼 약까지 섞이면 엉뚱한 약이 올라올 수 있어서입니다.
- **결과:** `CODEX`로 찾아도 고덱스캡슐이 1등으로 나옵니다(실제 DB).
- **아직 못 한 것:** 잘못 읽은 글자가 하필 다른 약의 진짜 각인이면(약 7%) 후보가 0개가 아니라서 못 잡습니다. 두 글자를 한꺼번에 틀린 경우(`C0DEX`)도 못 찾습니다.
- **배운 점:** 기능을 넣기 전에 "이 문제가 얼마나 자주 생기는지"와 "넣으면 후보가 몇 개로 늘어나는지"를 같이 재 봤습니다.

**코드** · [app/services/pill_search.py 6줄(글자 짝 표)](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L6), [266~273줄(0개일 때만 다시 찾기)](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/services/pill_search.py#L266-L273)

```python
SIMILAR_LETTERS = [("C", "G"), ("1", "7"), ("R", "1"), ("P", "F"), ("O", "0")]

# 일치하는 약을 못 찾았을 때
if not pills:
    changed_keys = []
    for text in texts:
        key = make_key(text).replace(LOGO_WORD, "")
        changed_keys += similar_keys(key=key)

    pills = find_pills(session=session, keys=changed_keys)
```

---

## 코드와 테스트

### 10. 같은 각인이 두 번 채점됐다

**직접 발견** (코드를 따라 읽다가)

- **문제:** 사진 한 장으로 찾을 때 AI가 각인을 뒷면 칸에 적으면, 첫째와 둘째 각인에 같은 값이 들어가서 같은 각인으로 점수를 두 번 받았습니다.
- **원인:** 사진이 한 장일 때와 두 장일 때를 같은 코드로 처리하고 있었습니다. 테스트도 다 통과했고 코드 리뷰에서도 안 나왔는데, 제가 값을 하나씩 넣어 보면서 코드를 따라 읽다가 발견했습니다.
- **해결:** 사진 한 장일 때와 두 장일 때를 `if` / `else`로 나눴습니다.
- **배운 점:** 테스트와 리뷰를 다 통과해도, 직접 값을 넣어 가며 따라 읽어야 보이는 버그가 있었습니다.

**코드** · [app/routers/pills.py `identify` 52~67줄, 색과 모양 줄은 줄임](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/routers/pills.py#L52-L67)

```python
if second_photo:
    second = read_photo(photo=second_photo)
    # 사진마다 한 면만 찍혀 있으니 각 면의 각인도 사진마다 하나씩 꺼낸다.
    imprint = join_face(features=features)
    second_imprint = join_face(features=second)
    ...
# 사진이 한 장일 때
else:
    second = None
    imprint = features.imprint_front or ""
    second_imprint = features.imprint_back
    ...
```

### 11. 사진을 더 올렸더니 못 찾았다

- **문제:** 가바페닌캡슐을 각인 면 한 장으로는 찾았는데, 각인 없는 면까지 두 장을 올리니까 못 찾았습니다.
- **원인:** 두 장일 때 사진마다 각인 칸을 하나씩만 꺼내고 있어서, `Hanmi`만 쓰고 `100`은 버리고 있었습니다.
- **해결:** 사진마다 각인 칸 두 개를 이어 붙여서 그 사진의 각인으로 쓰게 했습니다. 코드와 테스트로 고쳤고, 실제 사진 두 장으로 다시 확인하지는 못했습니다.
- **배운 점:** 사진을 더 주면 결과가 좋아져야 정상인데 나빠졌다면, 입력을 합치는 부분부터 의심해야 한다는 걸 알게 됐습니다.

**코드** · [app/routers/pills.py 23~29줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/routers/pills.py#L23-L29)

```python
# 사진 한장에는 한면만 보이기 때문에 AI가 두칸에 나눠 적은 글자는 이어 붙인다.
def join_face(features: PillFeatures) -> str:
    parts = []
    for imprint in [features.imprint_front, features.imprint_back]:
        if imprint:
            parts.append(imprint)
    return " ".join(parts)
```

### 12. 테스트가 조용히 하나 사라졌다

- **문제:** 테스트를 하나 추가했는데 69가 아니라 68 passed가 나왔습니다.
- **원인:** 새로 만든 테스트 이름이 기존 테스트(`test_history_limit`)와 같아서, 파이썬이 뒤에 있는 함수로 앞 함수를 덮어써 버렸습니다. pytest는 이걸 경고해 주지 않았습니다.
- **해결:** `ruff check`의 F811(같은 이름을 다시 정의함)로 찾았고, 새 테스트 이름을 `test_history_name`으로 바꿨습니다.
- **배운 점:** 테스트를 추가하면 개수가 하나 늘었는지 꼭 봅니다. 커밋 전에 `ruff check`를 돌리고, 지금은 GitHub Actions가 main 푸시와 PR마다 자동으로 돌려 줍니다.

**코드** · 이름을 나눈 두 테스트 ([`test_history_limit` 150줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/tests/test_confirmations.py#L150), [`test_history_name` 218줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/tests/test_confirmations.py#L218))

```text
$ uv run ruff check .
F811 Redefinition of unused `test_history_limit`   (출력 모양 예시)
```

```python
def test_history_limit(memory_engine):  # 최근 50개만 보여 주는지
    ...


def test_history_name(memory_engine):  # 원래 같은 이름이었던 약 이름 검색 테스트
    ...
```

### 13. 테스트가 실수를 못 잡았다

- **문제:** `back == first`를 `first == first`로 잘못 썼는데도 순위 테스트가 통과했습니다.
- **원인:** 후보 약이 하나뿐인 테스트는 점수가 0이어도 어차피 1등이라, 점수 줄을 지워도 통과합니다.
- **해결:** 코드를 일부러 망가뜨려서 테스트가 실패하는지 확인하기 시작했습니다(뮤테이션 테스트, 도구 없이 복사본에서 직접 했습니다). 순위 테스트에는 질 만한 경쟁 약을 꼭 같이 넣고, 작은 함수는 따로 테스트합니다.
  - 망가뜨려도 아무 테스트가 안 깨지는 조건을 따져 보니 결과에 영향이 없는 조건이어서 지운 적도 있습니다. 반대로 영향은 있지만 아주 드문 경우라서 테스트 없이 둔 조건도 있습니다.
- **배운 점:** 테스트가 통과하는 것과 테스트가 버그를 잡아 주는 건 다른 얘기였습니다. 그 뒤로 검색 기능을 끝낼 때 망가뜨려 보기를 하고 있고, 캡슐 이어 붙이기(4번)도 이렇게 빈 테스트를 찾아 메웠습니다.

**코드** · 경쟁 약을 넣은 순위 테스트 예시 ([tests/test_pill_search.py 435~443줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/tests/test_pill_search.py#L435-L443))

```python
# 이어 붙인 글자(+3)가 로고 + 숫자(+2) 약을 이겨야 한다. 점수 줄을 지우면 이 테스트가 실패한다.
def test_joined_win_logo(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="마크", print_back="100"))
        session.add(Pill(item_seq="2", print_front="Hanmi 100"))
        session.commit()

        pills = search_pills(session=session, imprint="Hanmi", second_imprint="100")

    assert pills[0].item_seq == "2"
```

### 14. 새로 찾기를 여러 번 눌러야 첫 화면으로 갔다

**직접 발견** (휴대폰으로 써 보다가)

- **문제:** 결과 화면에서 후보 카드를 펼쳤다가 다시 찾으면, "새로 찾기"를 몇 번이나 눌러야 첫 화면으로 돌아갔습니다.
- **원인:** 휴대폰 뒤로 가기로 카드를 접을 수 있게, 카드를 펼칠 때 브라우저 기록을 한 칸 쌓고 있었습니다(`history.pushState`, 다른 카드로 바꾸면 `replaceState`로 같은 칸을 바꿈). 그런데 다시 찾을 때 이 칸을 안 지워서 빈 기록이 남았습니다.
- **해결:** 다시 찾을 때 카드 칸이 남아 있으면 `history.back()`으로 이전 기록으로 한 칸 이동하고, 그때 들어오는 `popstate` 한 번은 화면을 건드리지 않고 넘기게 했습니다.
- **배운 점:** 브라우저 기록은 화면 상태와 따로 쌓였습니다. 화면을 바꾸는 길(카드 펼치기, 다시 찾기, 새로 찾기)마다 기록이 몇 칸인지 같이 맞춰 줘야 했습니다.

**코드** · [app/static/index.html 2738~2744줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/static/index.html#L2738-L2744), [popstate 처리 3204~3208줄](https://github.com/FEY888/pill_finder/blob/9e54b612b1bbb01aa8c587d2a54322b8edd065c3/app/static/index.html#L3204-L3208)

```js
let isSkippingPop = false;
function resetChoice() {
  if (history.state?.isPicked) {
    isSkippingPop = true; // 이번에 오는 popstate 한 번은 건너뛴다
    history.back(); // 카드를 펼칠 때 쌓은 칸에서 이전 기록으로 한 칸 이동
  }
  ...
}

window.addEventListener("popstate", (event) => {
  if (isSkippingPop) {
    isSkippingPop = false;
    return;
  }
  ...
```
