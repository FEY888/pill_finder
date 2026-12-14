# pharm-ax

**약사가 약국에서, 환자가 가져온 약(지참약)이 무엇인지 빠르게 식별하는 도구.**
사진(필요하면 각인·모양·색 직접 입력)으로 식약처 데이터에서 후보 약을 찾고, 효능과 주의사항을 출처와 함께 보여 준다.
실제 약국에서 쓰는 것이 목표라서 기능 수보다 **정확하고 버그 없는 것**이 우선이다.

포트폴리오 2호 (1호: 나을한의원 Q&A 봇, `~/Desktop/naeul-clinic-bot`).
전역 지침(`~/.claude/CLAUDE.md`)과 충돌하면 이 파일을 따른다.

## 작업 방식 (이 프로젝트 전용)

- 항상 한국어로 답한다.
- **코드는 사용자가 직접 친다.** (2026-12-13 다시 결정. 학습이 목적이다)
  - Claude는 코드를 **채팅에 보여 주기만** 하고, 파일에 쓰지 않는다. "만들어줘"라고 해도 먼저 보여 주고 사용자가 치게 한다.
  - Claude가 파일에 직접 써도 되는 것: 문서(`CLAUDE.md`, README, `docs/`), 데이터 파일, 프론트엔드 HTML. 그 밖에는 사용자가 "네가 직접 파일에 써"라고 분명히 말할 때만 쓴다.
  - 한 번에 작게(파일 하나, 함수 하나) 보여 주고, 핵심 줄마다 "왜"를 붙인다. 사용자가 다 치면 리뷰하고 테스트를 돌려 준다.
  - TS·NestJS에 빗대어 설명하고, 공식 문서를 근거로 든다.
  - **항상 쉽게 간다.** 동작하는 핵심 몇 줄을 먼저 치게 하고 결과를 직접 보게 한다. 방어 코드(예외 처리, 검증, 보안)는 그다음에 하나씩 붙이고, 붙이기 전에 "이게 없으면 뭐가 터지는지"를 먼저 보여 준다. 한 번에 새 개념을 여러 개 얹지 않는다. (2026-12-14 사용자 요청)
  - **보여 줄 코드는 공식 문서를 기준으로 쓰고, 사용자에게 보여 주기 전에 Codex(Orca 워커, `--agent codex`)에게 리뷰를 받는다.** 리뷰에서 나온 지적과 반영 여부를 함께 알려 준다. (2026-12-14 사용자 요청)
- 코드 스타일: 신입이 쓴 것처럼 쉽게. 이름은 짧은 영어. 테스트 이름은 2~4단어. 함수 호출은 키워드 인자. 미리 만드는 추상화 금지.
- 사용자가 자주 빼먹는 것을 짚어 준다: 명령 앞 `uv run`, 커밋 전 `uv run ruff format .`.
- 패키지를 새로 설치하기 전에 이유를 말하고 승인을 받는다.
- 비밀값: 키를 채팅에 붙여 달라고 하지 않는다. 붙여 넣었으면 키를 바꾸라고 권한다. `.env`는 읽지 않는다.

## 명령

```bash
uv run fastapi dev        # 실행, http://127.0.0.1:8000/health
uv run pytest             # 테스트
uv run ruff check .       # 린트
uv run ruff format .      # 포맷 (커밋 전)
uv run python -m scripts.download_pills   # 식약처 낱알식별 전체 → data/pills.json (가끔)
```

## 구조

- `app/services/`: 판단 로직. 인터넷 없이 테스트할 수 있어야 한다.
- `app/clients/`: 외부 호출(OpenAI, 식약처 API). 테스트에서는 `patch`로 가짜로 바꾸고 `call_args.kwargs`로 보낸 값을 확인한다.
- `scripts/download_pills.py`: 식약처 낱알식별 전체를 받아 `data/pills.json`으로 저장한다. 가끔 손으로 돌린다.
- DB는 없다. 앱이 시작할 때 `data/pills.json`을 메모리에 올리고, 검색은 `services/`에서 한다(설계 결정 9).
- 비밀값은 `app/config.py`의 `Settings`(pydantic-settings)로 읽는다: `OPENAI_API_KEY`(pharm-ax 전용 프로젝트 키), `MFDS_SERVICE_KEY`(data.go.kr **Decoding 키**).

## 흐름

```
약사가 사진을 찍는다 (주 경로)
  → 비전 AI가 특징을 뽑는다 (모양, 색, 앞/뒤 각인)   ← structured output
  → 메모리에 올린 낱알식별 데이터에서 각인·모양·색으로 점수를 매겨 검색 (식약처 호출 없음)
  → 후보 3~5개를 식약처 알약 사진과 함께 보여 준다 (AI가 읽은 특징도 함께 표시)
  → 약사가 실물과 비교해 하나를 고른다
     맞는 후보가 없으면: AI가 읽은 값이 채워진 입력칸을 약사가 고쳐서 다시 검색
  → 품목기준코드(ITEM_SEQ)로 e약은요 조회 (효능, 부작용)
     없으면(처방약) 제품 허가정보 API(DrugPrdtPrmsnInfoService08)로 조회
  + 회수·판매중지 API로 회수 여부 확인 → 회수된 약이면 화면 맨 위에 경고
```

API: `POST /identify`(사진 → 특징 + 후보), `POST /search`(고친 특징 → 후보), `GET /drugs/{item_seq}`(설명 + 회수 여부). 에러는 "결과 없음"(200, 빈 목록)과 "외부 API 장애"(503)를 구분한다. `/search`는 외부 호출이 없어서 식약처 장애와 상관없이 동작한다.

## 설계 결정 (면접 포인트, 바꾸려면 사용자와 먼저 상의)

1. **AI가 약 이름을 맞히게 하지 않는다.** AI는 사진에 보이는 것만 글로 옮기고, 약 이름은 식약처 데이터에서 찾는다. 그럴듯하게 틀린 약 이름은 위험하기 때문이다. (나을한의원 RAG의 "책자에 있는 내용만 답한다"와 같은 원칙)
2. **결과는 후보로 보여 주고, 확정은 약사가 한다.** 각 정보에 출처(식약처, 어느 API)를 붙여 약사가 근거를 확인할 수 있게 한다.
3. **사진이 주 경로, 직접 입력은 보완.** 약국에서는 사진 한 장이 타이핑보다 빠르다(2026-12-13 사용자 결정). 비전 AI는 작은 각인을 자주 틀리므로, 맞는 후보가 없으면 AI가 읽은 값을 약사가 고쳐서 다시 검색한다. 평가 세트에서 사진 경로의 Hit Rate@5가 너무 낮으면 순서를 다시 논의한다.
4. **사진은 저장하지 않는다.** 약국에서는 약 봉투에 환자 이름이나 병원명이 찍혀 있을 수 있어서, 분석만 하고 버린다. 사진과 입력값은 로그에 남기지 않는다.
5. **tool calling은 쓰지 않는다.** 흐름이 고정되어 있어서 AI가 고를 일이 없다.
6. **LangGraph는 지금 쓰지 않는다.** LangChain은 MVP를 openai SDK로 다 만든 다음에, 특징 뽑기 함수 하나만 바꿔 보고 Hit Rate@5로 비교해서 `docs/`에 적는다.
7. **모델을 직접 학습시키지 않는다.** 공공데이터 알약 이미지는 평가 세트(정답 있는 사진 30~50장, Hit Rate@5)로만 쓴다.
8. **회수·판매중지 경고는 MVP에 넣는다**(2026-12-13 결정). 환자가 가져온 약이 회수된 약일 수 있어서다. 상태는 `recalled` / `none` / `unknown` 3개로 둔다. 조회가 실패했을 때 "회수 없음"으로 보여 주면 약사가 안전하다고 착각하기 때문이다. 회수 조회가 실패해도 설명 조회는 막지 않는다.
9. **낱알식별은 전체를 받아 두고 우리 코드에서 검색한다**(2026-12-13 결정).
   - 이유: 식약처 API는 각인·모양·색으로 검색할 수 없다. 전체가 25,549건이라 JSON 파일로 메모리에 올려도 부담이 없다. 검색할 때 외부 호출이 없어서 식약처가 멈춰도 검색은 된다. 검색 로직이 순수 함수라 테스트가 쉽다.
   - 고르지 않은 대안: SQLite는 이 규모에 과하다(데이터가 커지거나 갱신이 잦아지면 그때 옮긴다). 요청마다 API 호출은 각인 검색이 안 돼서 불가능하다.
   - 각인 오독(O↔0 등)은 표준 라이브러리 `difflib`로 유사도 점수를 매긴다. 새 패키지는 넣지 않는다.
   - 검색은 `services/pill_search.py`의 `search_pills` 함수 하나 뒤에 둔다. 저장 방식을 바꾸더라도(예: PostgreSQL `pg_trgm`) 이 함수 안쪽만 고치면 되고, router·schemas·화면은 그대로다. `pg_trgm`은 바꿀 이유가 생기기 전까지 쓰지 않는다.
   - 다운로드 스크립트는 `resultCode != "00"`이거나 받은 건수가 `totalCount`와 다르면 실패로 끝내고 기존 파일을 덮어쓰지 않는다(빈 데이터를 조용히 저장하는 버그 방지).

## 품질 기준 (실사용 목표)

- `services/`와 `clients/`의 모든 함수에 단위 테스트를 둔다. 정상, 빈 결과, 에러를 각각 확인한다.
- 식약처 API 장애·타임아웃·빈 응답·예상과 다른 응답 모양을 처리한다. 약사에게는 "검색 실패"와 "결과 없음"을 구분해서 보여 준다.
- 입력 검증은 API 경계에서 한다: 업로드 크기와 형식 제한, 입력 길이 제한.
- 외부 호출의 타임아웃은 상수로 둔다.

## 데이터 원칙

- 식약처 공공데이터만 쓴다. 병원·약국 내부 데이터나 환자 정보는 절대 쓰지 않는다.
- 복약 판단(먹어도 되는지, 바꿔도 되는지)은 하지 않는다. 판단은 약사가 한다.
- 출처(식품의약품안전처)를 화면에 표시한다.

## 단계

1. ~~프로젝트 준비~~ (완료, 커밋 전)
2. ~~식약처 낱알식별 API를 curl로 불러 보고 응답 필드 확인~~ (완료)
3. **의견을 줄 약사에게 묻기:** 지금 지참약을 어떻게 식별하는지, 어떤 도구(약학정보원 등)를 쓰는지, 뭐가 불편한지. 답에 따라 MVP 범위를 정한다. (코딩과 병행)
4. `clients/mfds.py` 낱알식별 페이지 조회 + `scripts/download_pills.py` → `data/pills.json` ← **진행 중 (사용자가 직접 다시 침)**
   - 2026-12-14: `mfds.py`(방어 5개)와 `tests/test_mfds_client.py`(6개) 완성. 다음은 `scripts/download_pills.py`와 테스트. `data/pills.json`은 이미 받아 둠.
5. `services/pill_search.py`: 각인·모양·색 점수 매기기, 상위 5개 + `POST /search`. 특징을 손으로 넣어 먼저 완성한다(사진 문제와 검색 문제를 따로 확인하려고).
5-1. `clients/mfds.py` 설명 조회(e약은요 → 허가정보) + 회수 조회 + `GET /drugs/{item_seq}`
6. 사진에서 특징 뽑기 (비전 모델 + structured output)를 앞에 붙인다. 실제 사진으로 정확도를 먼저 본다.
7. 화면(HTML), CI, Docker, 배포 → 약사에게 써 보게 하고 의견 반영
8. 평가 세트로 Hit Rate@5 측정 (실험 문서 + README 점수표)
9. (MVP 다음) **로컬 LLM 비교 실험:** 사용자의 Mac Studio(M1 Max, 32GB)에서 Ollama 등으로 비전 모델을 돌려, OpenAI와 Hit Rate@5·속도를 비교해 `docs/`에 적는다.
   - 이유: 로컬이면 사진이 밖으로 나가지 않는다(약국 개인정보). 대신 정확도가 낮을 수 있고, EC2에는 GPU가 없어 맥이나 약국 PC에서 돌려야 한다. 이 트레이드오프를 측정해서 결정한다.
   - 준비: 6단계에서 `clients/llm.py`의 모델 이름과 주소(`base_url`)를 config에서 읽게 만든다. 그러면 코드 수정 없이 바꿔 끼울 수 있다.
   - 확인할 것: 각인 읽기에 좋은 비전 모델, OpenAI 호환 API의 structured output·Responses API 지원 범위. Ollama는 설치 전에 승인을 받는다.
10. (MVP 다음, 원하면) **약사 피드백 저장(PostgreSQL):** 약사가 고른 후보, 고친 각인을 저장해 실사용 정확도를 잰다. 사진과 환자 정보는 저장하지 않는다.
   - 기존 코드를 고치지 않고 **추가만** 한다: `db.py`, `models.py`, `compose.yaml`(나을한의원에서 복사), `POST /feedback`, 화면의 "이 약이 맞아요" 버튼.
   - 면접 포인트: 읽기 전용 공공데이터는 메모리, 실사용에서 쌓이는 데이터는 DB. 데이터 성격에 따라 저장 방식을 나눴다.

## 미뤄 둔 할 일

- `fetch_pill_page` 응답 모양 방어: JSON이 리스트일 때, `header`가 `{}`일 때, `body`가 없을 때 `AttributeError`/`KeyError`가 새어 나온다(Codex 리뷰 2026-12-14). 5단계에서 Pydantic으로 응답 모양을 검사할 때 같이 고치고 `test_invalid_shape` 테스트를 붙인다.

## 아직 확인하지 않은 것 (기억으로 단정하지 말 것)

- **실제 약국에서 쓰기 전에:** 약 식별 소프트웨어가 의료기기 규제 대상인지 식약처 기준을 확인한다.
- 낱알식별 데이터(`data/pills.json`)를 git에 올려도 되는지 (공공데이터 이용 조건). 확인 전까지는 `.gitignore`에 넣는다.
- 인증키가 계정당 하나인지, e약은요에 처방약이 얼마나 빠져 있는지.
- 회수·판매중지 API를 ITEM_SEQ로 찾을 수 있는지, 제품명으로만 찾아야 하는지. 제품명으로만 된다면 이름이 비슷한 다른 약이 걸리지 않게 매칭 규칙을 `services/`에 둔다.
- 평가용 알약 이미지 데이터의 용량, 이용 조건, 일부만 받을 수 있는지.

## 확인한 것

- 낱알식별 요청주소: `https://apis.data.go.kr/1471000/MdcinGrnIdntfcInfoService03/getMdcinGrnIdntfcInfoList03` (2026-12-13, data.go.kr 화면에서 확인)
- 낱알식별 요청변수는 `serviceKey`, `pageNo`, `numOfRows`, `type`(xml/json, 기본 xml), `item_name`, `entp_name`, `item_seq`, `img_regist_ts`, `edi_code`, `bizrno`뿐이다.
- 낱알식별 응답(`type=json`): `{"header": {"resultCode": "00", ...}, "body": {"totalCount", "items": [...]}}`. 키가 비면 다른 모양(`OpenAPI_ServiceResponse.cmmMsgHeader.errMsg = "SERVICE_KEY_IS_NULL"`)으로 온다.
  - 쓸 필드: `ITEM_SEQ`, `ITEM_NAME`, `ENTP_NAME`, `ITEM_IMAGE`(nedrug 사진 URL), `PRINT_FRONT`, `PRINT_BACK`, `DRUG_SHAPE`(예: "타원형"), `COLOR_CLASS1`, `COLOR_CLASS2`(예: "하양"), `LINE_FRONT`, `LINE_BACK`(분할선), `LENG_LONG`, `LENG_SHORT`, `THICK`(mm, 문자열), `FORM_CODE_NAME`, `ETC_OTC_NAME`(일반/전문), `MARK_CODE_FRONT`, `MARK_CODE_BACK`(로고 마크)
  - 빈 값은 `null` 또는 `""`로 섞여 온다. 숫자도 문자열로 온다.
  - 색은 "흰색"이 아니라 "하양"처럼 식약처 고유 표기다. `CHART`(성상 설명, 예: "장방형")와 `DRUG_SHAPE`(예: "타원형")가 다를 수 있다. 검색은 `DRUG_SHAPE`를 기준으로 한다.
- 낱알식별 전체 25,549건 (2026-12-13). `numOfRows` 최대 500 → 전체를 받으려면 요청 52번. 다운로드는 약 40초, 필드를 줄인 `data/pills.json`은 약 15.7MB.
- **`ITEM_SEQ`는 낱알마다 유일하지 않다.** 한 품목에 용량별 낱알이 여러 개인 경우가 있다(10개 품목, 예: 라믹탈정 25/50/100mg → 각인 GSEE1·GSEE5·GSEC7). 후보는 낱알(행) 단위로 다루고, `ITEM_SEQ`로 중복을 제거하지 않는다.
- `DRUG_SHAPE` 값 11가지: 원형, 타원형, 장방형, 기타, 팔각형, 사각형, 삼각형, 마름모형, 육각형, 오각형, 반원형.
- `COLOR_CLASS1`에는 "하양", "분홍", "노랑" 같은 단색 외에 "노랑, 투명"처럼 쉼표로 묶인 값도 있다(캡슐).
- 앞 각인(`PRINT_FRONT`)이 없는 낱알 313건. 로고만 찍힌 낱알은 `PRINT_FRONT`에 "마크"라고 들어 있다.
- **에러도 `header.resultCode`로 온다.** 정상은 `"00"`. 예: `numOfRows=1000`이면 `{"header": {"resultCode": "11", "resultMsg": "... numOfRows maximum is =[500]"}, "body": {}}`. HTTP 상태 코드만 보지 말고 `resultCode`를 반드시 확인한다.
- HTTP 상태 코드(2026-12-14 확인): 관문(게이트웨이) 에러 `SERVICE_KEY_IS_NULL`은 **401**, 식약처 쪽 에러 `resultCode="11"`(numOfRows 초과)은 **2xx**로 와서 `raise_for_status()`로는 안 잡힌다. 그래서 둘 다 확인해야 한다.
- **각인·모양·색으로는 검색할 수 없다.** 그래서 설계 결정 9(전체를 받아 두고 직접 검색)로 바꿨다.
- curl로 부르는 방법: 키는 `read -s MFDS_KEY`로 넣고, `curl -s -G "주소" --data-urlencode "serviceKey=$MFDS_KEY" ...`. 에러를 볼 때는 `| python3 -m json.tool`을 빼고 원문을 본다.

## 나을한의원 봇에서 가져올 것 (`~/Desktop/naeul-clinic-bot/`)

- `app/config.py`: postgres 5줄, `database_url`, `quote_plus` import를 지우고 `mfds_service_key: str` 추가.
- `tests/test_health.py`: 그대로.
- `app/clients/llm.py`: Responses API 사용법, 에러는 `LLMUnavailableError` → 503, 타임아웃은 상수.
- `app/main.py`의 `/` 라우트: `FileResponse`로 `app/static/index.html`, 경로는 `Path(__file__).parent` 기준.
- `.github/workflows/test.yml`: action은 SHA로 고정. `Settings()` 때문에 가짜 env가 필요하고, 이번에는 `MFDS_SERVICE_KEY`도 넣는다.
- `Dockerfile`, `.dockerignore`: uv 공식 문서 방식(`UV_NO_DEV`, `uv sync --locked`, `fastapi run`).
