from unittest.mock import patch

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import Pill
from scripts.download_pills import (
    DownloadMismatchError,
    download_all_pills,
    save_pills,
    trim_pill,
)


def fake_page(total_count: int, item_seqs: list[str]) -> dict:
    items = [{"ITEM_SEQ": item_seq} for item_seq in item_seqs]
    return {"totalCount": total_count, "items": items}


# 다음페이지도 잘 다듬어지는지?
def test_trim_next_pages():
    pages = [
        fake_page(total_count=501, item_seqs=["1"] * 500),
        fake_page(total_count=501, item_seqs=["2"]),
    ]
    with patch("scripts.download_pills.fetch_pill_page", side_effect=pages):
        pills = download_all_pills()

    assert pills[-1]["item_seq"] == "2"


# 소문자로 잘 다듬어지는지?
def test_trim_fields():
    item = {"ITEM_SEQ": "202200407", "PRINT_BACK": "", "BIZRNO": "1068649891"}

    pill = trim_pill(item=item)

    assert pill["item_seq"] == "202200407"
    assert pill["print_back"] is None
    assert "bizrno" not in pill


# 마크, 보험코드, 분할선, 크기 칸도 새로 받는다.
def test_tirm_new_fields():
    item = {
        "ITEM_SEQ": "1",
        "MARK_CODE_FRONT_ANAL": "dw,cW",
        "EDI_CODE": "123456789",
        "LINE_FRONT": "+",
        "LENG_LONG": "8.1",
        "THICK": "3.2",
    }

    pill = trim_pill(item=item)

    assert pill["mark_code_front_anal"] == "dw,cW"
    assert pill["edi_code"] == "123456789"
    assert pill["line_front"] == "+"
    assert pill["leng_long"] == "8.1"
    assert pill["thick"] == "3.2"


# 식약처가 전체 501건 이라 해 놓고 실제 더 적게 주는 경우 에러 던진다.
def test_count_mismatch():
    pages = [
        fake_page(total_count=501, item_seqs=["1"] * 500),
        fake_page(total_count=501, item_seqs=[]),
    ]
    with (
        patch("scripts.download_pills.fetch_pill_page", side_effect=pages),
        pytest.raises(DownloadMismatchError, match="건만"),
    ):
        download_all_pills()


# 식약처 장애로 0건을 받게 되면 저장하면 안되고 에러 던진다.
def test_zero_count():
    pages = [fake_page(total_count=0, item_seqs=[])]
    with (
        patch("scripts.download_pills.fetch_pill_page", side_effect=pages),
        pytest.raises(DownloadMismatchError, match="0건을"),
    ):
        download_all_pills()


# 다운로드 받았는데 받은 전체 건 수가 달라졌을 때 (예: 1페이지 500, 2페이지 502)
def test_count_changed():
    pages = [
        fake_page(total_count=501, item_seqs=["1"] * 500),
        fake_page(total_count=502, item_seqs=["2"]),
    ]
    with (
        patch("scripts.download_pills.fetch_pill_page", side_effect=pages),
        pytest.raises(DownloadMismatchError, match="전체 건 수 바뀜"),
    ):
        download_all_pills()


# 저장하면 기존 약을 지우고 새로 넣는다.
def test_save_pills():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)

    pills = [trim_pill(item={"ITEM_SEQ": "1"}), trim_pill(item={"ITEM_SEQ": "1"})]
    with patch("scripts.download_pills.engine", engine):
        save_pills(pills=pills)
        save_pills(pills=pills)

    with Session(engine) as session:
        saved = session.exec(select(Pill)).all()

    assert len(saved) == 2


# Pill 테이블은 모르는 칸은 에러 없이 버리므로 새로운 데이터 칸이 DB에 저장되는지 본다.
def test_save_new_fields():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)

    pills = [trim_pill(item={"ITEM_SEQ": "1", "EDI_CODE": "123456789", "THICK": "3.2"})]
    with patch("scripts.download_pills.engine", engine):
        save_pills(pills=pills)

    with Session(engine) as session:
        saved = session.exec(select(Pill)).one()

    assert saved.edi_code == "123456789"
    assert saved.thick == "3.2"


# 새 데이터 넣다가 실패 시 롤백하여 기존 데이터는 그대로 남는다.
def test_save_rollback():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)

    with patch("scripts.download_pills.engine", engine):
        save_pills(pills=[trim_pill(item={"ITEM_SEQ": "1"})])

        broken = [trim_pill(item={"ITEM_SEQ": "2"}), {"item_seq": None}]
        with pytest.raises(IntegrityError):
            save_pills(pills=broken)

        with Session(engine) as session:
            saved = session.exec(select(Pill)).all()

        assert [pill.item_seq for pill in saved] == ["1"]
