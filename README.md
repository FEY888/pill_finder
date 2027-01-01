# PharmAX: 지참약 식별 (너 누구약?)

[![test](https://github.com/FEY888/pill_finder/actions/workflows/test.yml/badge.svg)](https://github.com/FEY888/pill_finder/actions/workflows/test.yml)

**약사가 환자가 가져온 약(지참약)을 사진 한두 장으로 찾는 휴대폰 웹 앱입니다.**
AI가 사진에서 각인·색·모양을 읽고, 식약처 낱알식별 데이터 25,562건에서 비슷한 약을 점수순으로 보여 줍니다. 어떤 약인지 확정은 약사가 합니다.

![첫 화면과 결과 화면](docs/images/screens.jpg)

<sub>왼쪽: 첫 화면(촬영 안내) · 오른쪽: 결과 화면(내 사진과 식약처 사진 비교, 특징별 일치 여부, 보험코드). 내 사진 자리는 예시 그림입니다.</sub>

> 개발 중입니다. `https://pharmax.medcode.dev`에 배포했고(비밀번호로 잠금), 근무지 약사님들께 휴대폰으로 보여 드리며 고치고 있습니다. 실제 사진 정확도 측정이 남았습니다.

## 한눈에

| | |
| --- | --- |
| 문제 | 약 각인을 눈으로 읽어 하나씩 치는 일이 느리고, 작은 각인·로고·반쪽 약은 특히 어렵습니다 (약사 피드백) |
| 해결 | 사진이 입력칸을 채우고 약사는 틀린 칸만 고칩니다. AI가 일부를 잘못 읽어도 나머지 단서로 찾습니다 |
| 원칙 | AI에게 약 이름을 묻지 않기 · 확실하지 않은 단서는 걸러내지 않고 점수로만 쓰기 · 실패를 "없음"으로 숨기지 않기 |
| 기술 | Python, FastAPI, PostgreSQL, SQLModel, Alembic, OpenAI Responses API, pytest, GitHub Actions, Docker Compose, nginx, AWS EC2 |
| 테스트 | 108개, 외부 API는 가짜 응답. 일부러 코드를 망가뜨려 테스트가 잡는지도 확인 |

## 숫자로 본 개선

DB 전체로 돌린 시뮬레이션이라 **실제 사진 정확도는 아닙니다.** 행마다 가정한 조건이 다릅니다.

| 문제 | 전 | 후 |
| --- | --- | --- |
| 각인 칸에 "분할선" 글자가 섞인 약 (4,514개, 전체의 약 18%), 예: `V16`으로 `V분할선16` 찾기 | 검색 안 됨 | 찾음 |
| 로고 면만 찍었을 때 화면에 보이는 10개 안에 듦 (로고 면 1,770개, 로고를 닮은 글자로 읽고 색·모양은 맞게 읽었다고 가정) | 0% | 54% (10개로 자르기 전 후보 묶음에는 100%) |
| 앞뒤 각인을 맞게 읽었을 때 1등 (`마크 ELT`처럼 로고와 글자가 한 면에 있는 약 144개) | 17% | 89% |
| 글자 하나를 비슷한 글자로 잘못 읽었다고 가정 (`C`↔`G`, `O`↔`0` 등, 각인 14,273종) | 93%가 후보 0개 | 한 글자 바꿔 다시 찾기 (후보 중앙값 1개) |

## 동작 흐름

```mermaid
flowchart LR
    A[약 사진 1~2장] --> B[AI<br/>각인·색·모양 읽기]
    B --> C[PostgreSQL<br/>낱알 데이터 검색]
    C --> D[점수순 후보<br/>최대 10개]
    D --> E[약사가 실물과 비교]
    E -- 틀렸으면 --> F[읽은 값을 고쳐<br/>다시 찾기]
    F --> C
    E -- 맞으면 --> G[확정 기록 저장]
```

- AI에게 약 이름은 묻지 않습니다. 그럴듯하지만 틀린 이름을 답할 수 있어서, AI는 보이는 것만 읽고 약은 식약처 데이터에서 찾습니다.
- 식약처 API는 각인으로 검색할 수 없어서 전체를 받아 PostgreSQL에 두고 직접 검색합니다. 그래서 식약처 서버가 멈춰도 검색은 됩니다.
- 1등도 "정답"이 아니라 "가장 비슷한 후보"로 보여 주고, 각인·색·모양이 맞는지 한 줄씩 표시합니다. 약사가 확인 없이 1등을 믿지 않게 하려고요.

## 검색 방식

각인이 같은 약을 모은 뒤(대소문자, 공백, 점, 데이터에 섞인 "분할선"·"마크" 글자는 무시), 단서마다 점수를 더해 높은 순으로 보여 줍니다.

| 단서 | 점수 |
| --- | --- |
| 두 각인을 이어 붙이면 한 면과 같음 (캡슐 `Wal` + `C49` = `Wal C49`) | +3 |
| 읽은 각인 두 개가 앞뒤 면에 하나씩 맞음 | +2 |
| 각인을 두 개 입력했을 때, 한 면이 맞고 다른 면이 로고(마크)임 | +1 |
| 대소문자까지 같음 | 각인마다 +1 |
| 색이 같음 / 모양이 같음 | 각 +1 |
| 점수가 같을 때만: 반대 면이 맞고, 로고 면의 "닮은 글자" 목록에 읽은 글자가 있음 | 동점 순서 |

- 색이나 모양이 달라도 후보에서 빼지 않습니다. AI가 조명 때문에 색을 틀렸을 때 정답까지 사라지면 찾을 방법이 없어서입니다.
- AI가 로고를 글자로 읽으면(`dw`) 닮은 글자 목록으로 로고 약도 같이 찾고, 그래도 0개면 헷갈리는 글자 하나를 바꿔 한 번 더 찾습니다.

## 해결한 문제

| 문제 | 해결 |
| --- | --- |
| `V16`을 쳐도 안 나옴. 식약처가 `V분할선16`으로 저장 | 입력과 DB 양쪽에서 "분할선" 글자를 지우고 비교 |
| AI가 캡슐 글자를 맞게 읽었는데 못 찾음 (`Wal`/`C49` ↔ `Wal C49`) | 두 글자를 이어 붙여서도 찾기, 점수는 경쟁 약 수를 세어 +3 |
| 사진 두 장이 한 장보다 나쁨. 테스트는 전부 통과 | DB 전체 시뮬레이션으로 발견, 두 면 비교에서도 `마크` 지우기 |
| 로고 면만 찍으면 0개 | 식약처 "닮은 글자" 목록으로 로고 약도 찾기. 두 방법을 DB로 먼저 비교해서 고름 |
| 숫자 `1`을 `7`로 읽거나 빼먹음 | AI가 받은 사진부터 확인해 크게 찍게 하고, 지시문 한 문장 추가 (약 한 알 사진을 변형한 실험에서 `1`을 읽은 횟수 7/20 → 20/20) |

원인을 어떻게 찾았는지, 고친 코드, 배운 점까지 14개 문제를 [트러블슈팅 문서](docs/troubleshooting.md)에 정리했습니다.

## 확정 기록과 개인정보

- 약사가 "이 약이 맞아요"를 누르면 고른 약, 몇 등이었는지, AI가 읽은 값과 고친 값을 저장합니다. 확정한 건에서 정답이 몇 등이었는지, AI가 무엇을 잘못 읽었는지 볼 수 있습니다. 잘못 누르면 되돌리거나 지울 수 있습니다. (확정하지 않은 건은 남지 않아서, 실제 정확도는 정답을 붙인 사진 세트로 따로 잴 예정입니다.)
- 약 봉투에 환자 이름이 찍힐 수 있어서, 화면에서 약 부분만 잘라서 보내고 이 서버의 DB나 로그에는 사진을 남기지 않습니다. 확정 기록에도 사진은 들어가지 않습니다. OpenAI에는 `store=False`로 보내고, OpenAI 쪽 보관 정책은 실제로 쓰기 전에 확인할 예정입니다.

## API

| 요청 | 하는 일 |
| --- | --- |
| `POST /identify` | 사진 1~2장 → AI가 읽은 특징 + 후보 약 |
| `POST /search` | 고친 특징 → 후보 약 (AI를 다시 부르지 않음) |
| `POST /confirmations` | 약사가 고른 약 기록 |
| `GET /confirmations?name=` | 최근 확정 기록 50개, 약 이름으로 찾기 |
| `DELETE /confirmations/{id}` | 잘못 누른 기록 지우기 |

결과가 없으면 200과 빈 목록, OpenAI 장애와 AI 답이 양식에 안 맞는 경우는 503으로 나눠서 "없는 약"과 "지금 안 되는 것"을 헷갈리지 않게 했습니다.

## 실행 방법

Docker, uv, OpenAI API 키, [공공데이터포털](https://www.data.go.kr) 낱알식별 API 인증키(Decoding)가 필요합니다.

```bash
cp .env.example .env                       # 키와 DB 비밀번호 채우기
uv sync
docker compose up -d db                    # PostgreSQL만 (포트 5471)
uv run alembic upgrade head                # DB 표 만들기
uv run python -m scripts.download_pills    # 낱알 데이터 내려받기 (약 40초)
uv run fastapi dev                         # http://127.0.0.1:8000
```

DB를 처음 켜면 몇 초 걸려서, 연결 오류가 나면 잠시 뒤 그 명령부터 다시 실행하면 됩니다.
`docker compose up -d`(서비스 이름 없이)는 앱 컨테이너도 8000번으로 띄워서 `fastapi dev`와 부딪힙니다.

## 배포

```
휴대폰 ─HTTPS─> nginx (인증서, 비밀번호, 로그) ─> 127.0.0.1:8000 앱 컨테이너 ─> PostgreSQL 컨테이너
                                                             └─> OpenAI, 식약처 API
```

AWS EC2(Ubuntu, t3.small) 한 대에 Docker Compose로 앱과 DB를 띄우고, 서버에 직접 깐 nginx가 HTTPS와 비밀번호를 맡습니다. 앱은 `127.0.0.1`에만 열려 있어서 nginx를 거쳐야만 들어옵니다. 같은 서버의 다른 앱과도 nginx가 도메인 이름으로 나눕니다.

**처음 배포**

1. 서버: `docker.io`, `docker-compose-v2`, `docker-buildx`, `nginx`, `certbot`, `python3-certbot-nginx` 설치 (Ubuntu 패키지)
2. `git clone` → `.env` 직접 작성(`chmod 600`, git에 없음) → `sudo docker compose up -d --build` (표가 생기기 전이라 3번까지 API는 에러)
3. `sudo docker compose run --rm app alembic upgrade head` → `sudo docker compose run --rm app python -m scripts.download_pills`
4. 도메인 A 레코드 → 서버 탄력적 IP, 보안 그룹은 22·80·443만
5. [`deploy/nginx/pharmax-log.conf`](deploy/nginx/pharmax-log.conf)를 `/etc/nginx/conf.d/`에 두고, `listen 80` + `server_name` + `return 404`만 있는 사이트 설정을 `/etc/nginx/sites-available/pharmax`에 만든 뒤 `sudo ln -s /etc/nginx/sites-available/pharmax /etc/nginx/sites-enabled/` → `sudo nginx -t && sudo systemctl reload nginx` → `sudo certbot --nginx -d <도메인>`
6. certbot이 넣은 도메인·인증서 경로 줄은 그대로 두고, 나머지를 [`deploy/nginx/pharmax.conf`](deploy/nginx/pharmax.conf) 모양으로 맞추기
7. 비밀번호 파일을 만든 뒤 `sudo cat`으로 `pharmacist:$apr1$...`(콜론 뒤가 비어 있지 않음)인지 확인. 두 번 친 비밀번호가 다르면 빈 해시가 써집니다

```bash
printf 'pharmacist:%s\n' "$(openssl passwd -apr1)" | sudo tee /etc/nginx/pharmax.htpasswd > /dev/null
sudo chown root:www-data /etc/nginx/pharmax.htpasswd
sudo chmod 640 /etc/nginx/pharmax.htpasswd
sudo nginx -t && sudo systemctl reload nginx
```

**코드를 고친 뒤 다시 배포**

```bash
cd ~/pill_finder
git pull
sudo docker compose build                               # 새 코드로 이미지 먼저 만들기
sudo docker compose run --rm app alembic upgrade head   # 마이그레이션이 있을 때만, 새 이미지로
sudo docker compose up -d
```

`build`를 먼저 하는 이유: `run`은 이미 있는 이미지를 써서, 빌드 전에 돌리면 새 마이그레이션 파일이 없는 옛 이미지로 실행됩니다.
DB 데이터는 볼륨(`pgdata`)에 있어서 컨테이너를 다시 만들어도 남습니다. 되돌릴 때는 `git checkout <이전 커밋>` 뒤 `build`, `up -d`. 단, 그사이 마이그레이션으로 표가 바뀌었다면 옛 코드가 새 표와 맞지 않을 수 있어서 코드만 되돌리면 안 됩니다.

**매주 식약처 데이터 갱신** (root crontab, 서버 시간대 UTC → 한국 월요일 04:00)

```
0 19 * * 0 cd /home/ubuntu/pill_finder && { date -Is; /usr/bin/flock -n /tmp/pharmax-download.lock /usr/bin/docker compose run --rm -T app python -m scripts.download_pills; echo "exit=$?"; } >> /var/log/pharmax-download.log 2>&1
```

받다가 한 쪽이라도 실패하면 저장하지 않아서 기존 데이터가 그대로 남습니다(첫 시험에서 식약처 시간 초과로 실제로 확인). `flock`은 이전 실행이 안 끝났으면 이번 실행을 건너뜁니다.

**로그와 개인정보**

- 앱: 요청마다 `request id=... POST /identify 200 1234ms` 한 줄. 주소 뒤 `?검색어`와 본문은 남기지 않고, 예상 못 한 에러만 에러 흐름과 함께 남깁니다. 응답 헤더 `X-Request-ID`로 같은 요청을 찾습니다
- uvicorn 접속 로그는 끄고(`--no-access-log`), nginx 접속 로그는 `$uri`(검색어 없는 주소)만 남기며, nginx 에러 로그는 요청 줄 전체를 찍어서 이 사이트만 끕니다
- DB 에러 메시지에도 검색 값이 들어가지 않게 SQLAlchemy `hide_parameters=True`
- 컨테이너 로그는 10MB × 3개까지만 보관합니다
- 보기: `sudo docker compose logs app --tail 50`, `sudo tail /var/log/nginx/pharmax.access.log`, `sudo tail /var/log/pharmax-download.log`

## 테스트

```bash
uv run pytest
uv run ruff check .
```

OpenAI와 식약처 API는 가짜 응답으로 바꿔서 실제로 부르지 않습니다. GitHub Actions가 main 푸시와 PR마다 `ruff check`, `ruff format --check`, `pytest`를 돌립니다.

## 폴더 구조

```
app/
  routers/pills.py          API
  services/pill_search.py   각인 검색, 점수 계산
  services/confirmations.py 확정 기록
  clients/llm.py            OpenAI (사진 읽기)
  clients/mfds.py           식약처 API
  static/index.html         휴대폰 화면
alembic/                    DB 마이그레이션
scripts/download_pills.py   식약처 데이터 → PostgreSQL
deploy/nginx/               서버 nginx 설정 사본
Dockerfile, docker-compose.yaml
tests/
docs/troubleshooting.md     트러블슈팅 기록
```

## 개발 방식

설계는 AI 코딩 도구(Claude Code)와 상의하고 리뷰를 받았고, 코드는 직접 작성했습니다. 검색 기능은 넣기 전에 DB 전체로 효과와 부작용을 먼저 쟀습니다. 예를 들어 로고 면 찾기는 두 방법을 비교해서 기존 결과를 밀어내지 않는 쪽을 골랐습니다.

## 남은 일

- [ ] 실제 약 사진으로 정확도 측정 (정답이 후보 5개 안에 드는 비율)
- [x] 배포 (Docker, HTTPS, 비밀번호)
- [ ] 사진 없이 각인을 바로 치는 모드
- [x] 사진 한 장에 여러 약
- [ ] 반으로 쪼갠 약 찾기
- [x] AI 답이 양식에 맞지 않을 때도 503으로 돌려주기
- [ ] 식약처 다운로드가 한 쪽 시간 초과로 전체 실패하지 않게 쪽마다 다시 시도
- [ ] 약 상세(효능, 회수 여부, DUR)

## 데이터 출처

식품의약품안전처 의약품 낱알식별 정보 (공공데이터포털). 약을 식별하는 일을 돕는 도구이며, 복용 여부는 판단하지 않습니다.
