# 개념 노트

pharm-ax를 만들면서 새로 배운 개념을 쌓아 두는 곳이다.
각 개념은 **왜 필요한지 → 안에서 어떻게 동작하는지 → 우리 코드 어디에 있는지 → 면접 질문** 순서로 적는다.

## 목차

1. [찾기와 순위 나누기 (후보 모으기 → 줄 세우기)](#1-찾기와-순위-나누기)
2. [정규화: 비교하기 전에 양쪽을 똑같이 정리하기](#2-정규화)
3. [`or ""`: None을 빈 글자로 바꾸기](#3-or-)
4. [테스트에서 가짜 쓰기: `patch`, `return_value`, `call_args`](#4-테스트에서-가짜-쓰기)
5. [실수를 잡는 테스트 만들기: 정답을 잘려 나갈 자리에 두기](#5-실수를-잡는-테스트-만들기)
6. [의존성 주입: FastAPI `Depends`와 `SessionDep`](#6-의존성-주입)
7. [요청 본문 검증: Pydantic 모델과 `extra="forbid"`](#7-요청-본문-검증)
8. [DB 마이그레이션과 Alembic](#8-db-마이그레이션과-alembic)

---

## 1. 찾기와 순위 나누기

**왜:** 약 식별에서 가장 위험한 건 정답 약이 후보에서 **아예 빠지는 것**이다. 순위가 낮으면 약사가 내려서 보면 되지만, 빠지면 찾을 방법이 없다.

**어떻게:** 검색을 두 단계로 나눈다.

| 단계 | 하는 일 | 실수하면 | 그래서 |
|---|---|---|---|
| 찾기 | 대소문자·점·띄어쓰기·분할선을 무시하고 후보를 넓게 모은다 | 정답이 사라짐 | 최대한 넓게 |
| 순위 | 맞는 단서마다 점수를 더해 줄 세운다 | 정답이 조금 아래로 | 여기서 꼼꼼하게 |

색과 모양도 찾기에는 쓰지 않고 점수에만 쓴다(설계 결정 11 "필터가 아니라 랭킹"). 검색 엔진에서는 이 두 단계를 recall(후보 모으기)과 ranking(순위 매기기)이라고 부른다.

**우리 코드:** 찾기는 `search_pills`의 SQL(`clean_column`, `in_(keys)`), 순위는 `score_pill`과 `has_...` 함수들(`app/services/pill_search.py`).

**면접 질문**
- 검색을 어떻게 설계했나요? → 넓게 찾고 점수로 줄 세운다. 정답이 빠지는 것이 순위가 낮은 것보다 위험해서다.
- 각인의 점을 그냥 지우지 않은 이유는요? → `2.5`mg과 `25`mg은 다른 약이다. 찾을 때만 무시하고, 점까지 똑같으면 +1점을 줘서 순위로 구분한다.

---

## 2. 정규화

**왜:** 같은 각인도 적는 방식이 제각각이다. `D.W`/`DW`, `a15`/`A15`, `V분할선16`/`V16`. 그대로 비교하면 같은 약을 못 찾는다.

**어떻게:** 비교하기 전에 **양쪽을 같은 규칙으로** 정리한다. 한쪽만 정리하면 오히려 못 찾는다.

```
입력(AI가 읽은 값)  "d.w"   → 분할선·띄어쓰기 지움 → 점 지움 → 대문자 → "DW"
DB 값              "D.W"   → (똑같은 규칙)                        → "DW"
→ 같다
```

정리 규칙은 **한 함수에 모은다.** 여러 곳에 `.upper()`가 흩어져 있으면 한 곳을 빼먹기 쉽고(실제로 `clean_text`만 쓰고 `make_key`를 안 써서 대소문자 비교가 깨질 뻔했다), 새 규칙(예: 하이픈)을 넣을 때 여러 곳을 고쳐야 한다.

**우리 코드:** Python 쪽은 `make_key`, SQL 쪽은 `clean_column`. 둘은 같은 규칙이어야 한다.

**면접 질문**
- 공통 함수로 묶을 때와 안 묶을 때의 기준은요? → 같은 규칙이 여러 곳에 반복되고, 하나를 빼먹으면 조용히 틀리는 경우 묶는다. 반대로 `make_key`를 미리 해서 넘기는 방식은 부르는 쪽이 깜빡할 위험이 있어 각 함수가 직접 부르게 뒀다.

---

## 3. `or ""`

**왜:** DB 칸은 비어 있으면 `None`이다(앞 각인이 없는 약 313개). `None`에는 `.replace()`가 없어서 `clean_text(None)`은 에러가 난다.

**어떻게:** `값 or ""`는 값이 비었으면(`None`, `""`) 오른쪽 `""`을 쓴다. TS의 `value ?? ""`와 비슷하다.

빈 글자는 어떤 각인과도 같지 않아서 결과가 틀어지지 않는다. 단, **AI가 읽은 쪽도 빈 글자면** `"" == ""`가 참이 되므로, 정리한 다음 비었는지 먼저 검사한다(`if not first or not second: return False`).

**우리 코드:** `make_key(pill.print_front or "")`.

---

## 4. 테스트에서 가짜 쓰기

**왜:** 테스트에서 진짜 OpenAI를 부르면 돈이 들고, 느리고, 답이 매번 달라서 테스트가 흔들린다.

**어떻게:** `unittest.mock.patch`가 테스트하는 동안만 함수를 가짜로 바꿔 끼운다.

```python
with patch("app.routers.pills.search_pills", return_value=pills) as fake_search:
    client.post(...)
sent = fake_search.call_args.kwargs  # 가짜가 받은 인자
```

| 쓰는 것 | 뜻 |
|---|---|
| `return_value=x` | 가짜가 항상 `x`를 돌려준다. 진짜와 **같은 모양**이어야 한다(목록이면 `[...]`) |
| `side_effect=[a, b]` | 첫 번째 부를 때 `a`, 두 번째에 `b` (사진 두 장) |
| `call_args.kwargs` | 가짜에 무엇을 넘겼는지 확인 |

**주의:** patch 주소는 **쓰는 곳** 기준이다. `search_pills`는 `app.services.pill_search`에 있지만 라우터가 가져다 쓰므로 `app.routers.pills.search_pills`를 바꾼다. 이름에 오타가 있으면 `does not have the attribute`가 난다(`search.pills`처럼 점을 잘못 써도).

---

## 5. 실수를 잡는 테스트 만들기

**왜:** 테스트가 통과한다고 코드가 맞는 건 아니다. 틀린 코드도 통과하는 테스트는 아무것도 지켜 주지 않는다.

**어떻게:** "이 코드가 틀리면 어떻게 될까"를 먼저 생각하고, **틀린 코드에서는 실패하도록** 데이터를 놓는다.

- `test_exact_not_cut`: 정답을 11번째에 넣는다. 정렬 전에 10개로 자르는 틀린 코드면 정답이 잘려 나가 실패한다. 1번째에 넣으면 틀린 코드도 통과한다.
- `test_dot_both_first`: 오답을 먼저 넣는다. 동점이면 먼저 넣은 약이 위로 오므로, 정답이 점수로 이겨야만 통과한다.
- 두 약의 `item_seq`가 같으면 누가 1등이든 통과해 버린다. 확인하는 값은 서로 달라야 한다.

새 테스트는 **먼저 빨간불(실패)을 본다.** 처음부터 초록불이면 테스트가 잘못됐을 수 있다.

---

## 6. 의존성 주입

**왜:** 라우터는 DB 연결(`session`)이 필요하다. 함수 안에서 직접 만들면 닫는 걸 깜빡할 수 있고, 테스트에서 다른 DB로 바꿔 끼우기 어렵다.

**어떻게:** 매개변수에 `SessionDep`를 적으면 FastAPI가 요청마다 연결을 만들어 넣어 주고, 응답 뒤에 닫는다.

```python
def get_session():
    with Session(engine) as session:
        yield session  # 여기까지 실행하고 라우터에 넘김, 응답 뒤 with가 닫힘


SessionDep = Annotated[Session, Depends(get_session)]


def search(body: SearchRequest, session: SessionDep): ...
```

약사가 보내는 값(`body`)과 FastAPI가 넣어 주는 값(`session`)이 같은 자리에 있지만 출처가 다르다. NestJS에서 생성자에 `Repository`를 적으면 Nest가 넣어 주는 것과 같다.

**면접 질문**
- FastAPI의 `Depends`는 뭔가요? → 필요한 것을 함수가 직접 만들지 않고 프레임워크가 넣어 주는 의존성 주입이다. 자원을 자동으로 정리하고 테스트에서 바꿔 끼우기 쉽다.

---

## 7. 요청 본문 검증

**왜:** 바깥에서 들어오는 요청은 믿을 수 없다. 검사를 경계(API 입구)에서 한 번 하면 안쪽 코드는 값이 맞다고 믿고 쓸 수 있다.

**어떻게:** 매개변수 타입이 Pydantic 모델이면 FastAPI가 JSON 본문을 그 모양으로 읽고, 안 맞으면 **422**를 돌려준다.

- `color: Color | None` → 식약처에 없는 색(`"흰색"`)은 422
- `imprint: str` (기본값 없음) → 빠지면 422
- `model_config = ConfigDict(extra="forbid")` → 모르는 이름(`"shpae"`)이 오면 422. 기본값 `"ignore"`는 **조용히 버려서** 모양 점수가 몰래 빠지는 버그가 된다

NestJS의 DTO + `ValidationPipe({ forbidNonWhitelisted: true })`와 같다.

**우리 코드:** `SearchRequest`(`app/schemas.py`). AI 답 양식인 `PillFeatures`에는 `forbid`를 넣지 않았다(OpenAI가 양식대로만 답하게 강제해서).

---

## 8. DB 마이그레이션과 Alembic

**왜:** 코드는 git에 있지만 DB 표 구조는 없다. 표를 손으로 바꾸면 내 맥과 서버의 구조가 달라진다. `create_all`은 없는 표를 만들 뿐 있는 표는 못 고친다. 다시 만들 수 없는 데이터(확정 내역)가 생기는 시점에 도입했다.

**어떻게:**

1. **마이그레이션 파일 = 변경 한 번.** `upgrade()`(적용)와 `downgrade()`(되돌리기)가 있고, `down_revision`으로 앞 파일을 가리켜 사슬이 된다. git 커밋이 부모를 가리키는 것과 같다.
   ```
   (없음) ← a1: pill 표 ← b2: confirmation 표 ← head
   ```
2. **DB가 어디까지 적용했는지 기억한다.** DB 안의 `alembic_version` 표에 마지막 번호 하나만 적는다. `alembic upgrade head`는 그 번호 다음부터 끝까지 실행하므로 여러 번 쳐도 안전하다.
3. **자동 생성은 비교다.** `alembic revision --autogenerate`는 모델(코드)과 실제 DB를 비교해 차이를 파일로 써 준다. 그래서 모델을 못 불러오면 **표 삭제**를, 칸 이름을 바꾸면 **삭제 + 추가**(데이터 손실)를 만들 수 있다. 공식 문서도 생성된 파일은 항상 직접 검토하라고 한다.

| TypeORM | Alembic |
|---|---|
| `migration:generate` | `alembic revision --autogenerate -m "..."` |
| `migration:run` | `alembic upgrade head` |
| `migration:revert` | `alembic downgrade -1` |
| `migrations` 표(적용한 것 전부) | `alembic_version` 표(마지막 하나) |

| 파일 | 역할 |
|---|---|
| `alembic.ini` | 설정 |
| `alembic/env.py` | 어느 DB에 붙고 어떤 모델과 비교할지 |
| `alembic/script.py.mako` | 새 마이그레이션 파일의 틀. SQLModel 글자 타입 때문에 `import sqlmodel`을 넣는다 |
| `alembic/versions/` | 마이그레이션 파일. git에 커밋한다 |

**우리 프로젝트에 붙인 방법 (`alembic/env.py`)**

- `import app.models`: SQLModel은 `class Pill(SQLModel, table=True)`가 **실행되는 순간** 그 표를 `SQLModel.metadata`(표 목록)에 등록한다. 모델 파일을 불러오지 않으면 목록이 비어서, autogenerate가 "코드엔 표가 없다"고 보고 표 삭제를 만든다. 코드에서 이 이름을 직접 쓰지 않아도 불러오는 것 자체가 목적이라 `# noqa: F401`(안 쓰는 import 경고 끄기)을 붙인다.
- `target_metadata = SQLModel.metadata`: autogenerate가 DB와 비교할 코드 쪽 표 목록.
- `from app.db import engine`: 앱이 쓰는 DB 연결을 그대로 쓴다. 주소가 한 곳(`.env` → `settings`)에만 있고, `alembic.ini`에 비밀번호를 적지 않아도 되며, `alembic.ini`는 `%`를 특수 문자로 읽어서 생기는 문제도 피한다.
- online/offline 모드: online은 DB에 직접 붙어 실행하고, offline(`--sql`)은 실행할 SQL을 글로만 뽑는다. 우리는 online만 쓴다.
- `post_write_hooks`(`alembic.ini`): 새 마이그레이션 파일이 만들어지면 `ruff check --fix`와 `ruff format`을 자동으로 돌려 우리 규칙에 맞춘다. Alembic이 공식으로 제공하는 기능이다.

**이미 데이터가 있는 DB에 처음 붙일 때 (`stamp`)**

`create_all`로 이미 만든 표가 있으면 autogenerate는 차이가 없으니 빈 파일을 만든다. 두 가지 방법이 있다.

| 방법 | 언제 |
|---|---|
| 표를 지우고 autogenerate로 "표 만들기" 파일을 만든 뒤 `upgrade` | 데이터를 다시 만들 수 있을 때. 우리 `pill` 표(식약처에서 40초면 다시 받음) |
| 빈 DB에서 "표 만들기" 파일을 만들고, 기존 DB에는 `alembic stamp head`로 "이미 적용됨" 표시만 | 지울 수 없는 운영 DB |

`stamp`는 SQL을 실행하지 않고 `alembic_version`에 번호만 적는다.

**면접 질문**
- `create_all` 대신 마이그레이션을 쓴 이유는요? → 있는 표를 못 바꾸기 때문이다. 다시 만들 수 없는 데이터가 생기는 시점에 구조 변경을 파일로 남기고 되돌릴 수 있게 했다.
- autogenerate를 그대로 믿어도 되나요? → 아니다. 모델과 DB의 비교일 뿐이라 이름 변경을 삭제 + 추가로 보거나 표 삭제를 만들 수 있다. 생성 파일을 검토하고 적용한다.

참고: [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html), [Auto Generating Migrations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
