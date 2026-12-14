import logging

import httpx

from app.config import settings

PILL_LIST_URL = (
    "https://apis.data.go.kr/1471000/MdcinGrnIdntfcInfoService03"
    "/getMdcinGrnIdntfcInfoList03"
)

MFDS_TIMEOUT_SECONDS = 10
SUCCESS_CODE = "00"
# httpx는 INFO 로그에 요청 URL 전체를 남기는데 URL 안에 serviceKEY가 들어 있다.
logging.getLogger("httpx").setLevel(logging.WARNING)


class MfdsUnavailableError(Exception):
    """식약처 API를 쓸 수 없을 때 (시간초과, 키 오류, 결과 코드 오류 등) 던진다."""


def fetch_pill_page(page_no: int, rows: int) -> dict:
    """식약처 낱알 식별 API 한 페이지를 받아 body(totalCount, items)를 반환한다.
    - 응답을 못 받는 경우(요청 시간 초과, 연결 실패),
    - HTTP 4xx, 5xx(키 에러, 식약처API 관문 에러),
    - JSON이 아닌 응답,
    - header가 없는 응답,
    - resultCode가 "00"이 아닌 경우 (식약처 에러는 HTTP 200으로 온다.)
    """
    params = {
        "serviceKey": settings.mfds_service_key,
        "pageNo": page_no,
        "numOfRows": rows,
        "type": "json",
    }
    try:
        response = httpx.get(PILL_LIST_URL, params=params, timeout=MFDS_TIMEOUT_SECONDS)
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise MfdsUnavailableError(
            f"식약처 API 호출 실패: {type(error).__name__}"
        ) from None

    try:
        payload = response.json()
    except ValueError:
        raise MfdsUnavailableError(
            "식약처 응답이 JSON이 아님 (서버 점검 중일 수 있음)"
        ) from None

    header = payload.get("header")

    if header is None:
        raise MfdsUnavailableError(
            "식약처 응답에 header가 없음 (인증키 오류일 수도 있음)"
        )
    if header["resultCode"] != SUCCESS_CODE:
        raise MfdsUnavailableError(
            f"식약처 API 오류: resultCode={header['resultCode']}"
        )
    return payload["body"]
