import math

from sqlmodel import Session, delete

from app.clients.mfds import fetch_pill_page
from app.db import engine
from app.models import Pill

PAGE_SIZE = 500  # 식약처 numOfRows 최대값
KEEP_FIELDS = (
    "ITEM_SEQ",
    "ITEM_NAME",
    "ENTP_NAME",
    "ITEM_IMAGE",
    "PRINT_FRONT",
    "PRINT_BACK",
    "DRUG_SHAPE",
    "COLOR_CLASS1",
    "COLOR_CLASS2",
    "MARK_CODE_FRONT",
    "MARK_CODE_BACK",
    "MARK_CODE_FRONT_IMG",
    "MARK_CODE_BACK_IMG",
    "MARK_CODE_FRONT_ANAL",
    "MARK_CODE_BACK_ANAL",
    "EDI_CODE",
    "LINE_FRONT",
    "LINE_BACK",
    "LENG_LONG",
    "LENG_SHORT",
    "THICK",
)


class DownloadMismatchError(Exception):
    """식약처에서 받은 건 수와 내가 받은 전체 건 수가 다를 때 에러 던진다."""


def trim_pill(item: dict) -> dict:
    pill = {}
    for field in KEEP_FIELDS:
        # 식약처 API는 빈 값을 null이랑 ""을 섞어 보내므로 둘다 None 하나로 맞춘다.
        pill[field.lower()] = item.get(field) or None
    return pill


def download_all_pills() -> list[dict]:
    first_page = fetch_pill_page(page_no=1, rows=PAGE_SIZE)
    total_count = first_page["totalCount"]
    page_count = math.ceil(total_count / PAGE_SIZE)

    pills = []
    for item in first_page["items"]:
        pills.append(trim_pill(item=item))

    for page_no in range(2, page_count + 1):
        page = fetch_pill_page(page_no=page_no, rows=PAGE_SIZE)
        if page["totalCount"] != total_count:
            raise DownloadMismatchError("다운로드 중 전체 건 수 바뀜. 다시 실행할 것!")
        for item in page["items"]:
            pills.append(trim_pill(item=item))

    # 식약처에서 0건을 돌려주면 약 검색 결과가 전부 사라지므로 실패로 본다.
    if total_count == 0:
        raise DownloadMismatchError("식약처가 0건을 돌려줌")
    if len(pills) != total_count:
        raise DownloadMismatchError(
            f"전체 {total_count}건 중 {len(pills)}건만 받았습니다."
        )
    return pills


def save_pills(pills: list[dict]) -> None:
    # 지우기와 넣기를 트랜잭션으로 묶어서 넣다가 실패하면 지우기 전으로 되돌린다.
    with Session(engine) as session:
        session.exec(delete(Pill))
        for pill in pills:
            session.add(Pill(**pill))
        session.commit()


if __name__ == "__main__":
    pills = download_all_pills()
    save_pills(pills=pills)
    print(len(pills))
