from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.config import settings
from app.main import app
from app.models import Confirmation
from app.services.confirmations import (
    delete_confirmation,
    list_confirmations,
    save_confirmation,
)


@pytest.fixture
def memory_engine():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    return engine


client = TestClient(app)

# 화면이 보내는 칸만 넣은 가짜 요청
BODY = {"photo_count": 1, "item_seq": "1", "final_rank": 1, "searched_imprint": "A15"}


# 약사가 "이 약이 맞아요" 확정 버튼 누르면 그 기록이 DB에 남아야 한다.
def test_save_confirmation(memory_engine):
    with Session(memory_engine) as session:
        confirmation = Confirmation(
            model_name="gpt-test",
            photo_count=1,
            item_seq="1",
            final_rank=1,
            searched_imprint="A15",
        )
        save_confirmation(session=session, confirmation=confirmation)

    with Session(memory_engine) as session:
        saved = session.exec(select(Confirmation)).all()

    assert len(saved) == 1
    assert saved[0].item_seq == "1"


# 기록의 모델 이름은 서버 설정에서 한다. 화면에서 X (모델 비교 용이하게)
def test_confirm_model_name():
    saved = Confirmation(model_name="gpt-test", **BODY)

    with patch("app.routers.pills.save_confirmation", return_value=saved) as save:
        response = client.post("/confirmations", json=BODY)

    assert response.status_code == 200
    assert save.call_args.kwargs["confirmation"].model_name == settings.openai_model


#  약 확정 할 때 식약처 사진 주소도 받아서 내역에서 어떤 약인지 알아보게 한다.
def test_confirm_image():
    body = {**BODY, "item_image": "https://example.com/pill.jpg"}
    saved = Confirmation(model_name="gpt-test", **BODY)

    with patch("app.routers.pills.save_confirmation", return_value=saved) as save:
        response = client.post("/confirmations", json=body)

    assert response.status_code == 200
    assert (
        save.call_args.kwargs["confirmation"].item_image
        == "https://example.com/pill.jpg"
    )


# 약 확정할 때 보험코드도 받아 두기
def test_confirm_edi_code():
    body = {**BODY, "edi_code": "123456789"}
    saved = Confirmation(model_name="gpt-test", **BODY)
    with patch("app.routers.pills.save_confirmation", return_value=saved) as save:
        response = client.post("/confirmations", json=body)

    assert response.status_code == 200
    assert save.call_args.kwargs["confirmation"].edi_code == "123456789"


# 화면이 서버로 model_name을 보내면 422로 막기
def test_reject_model_name():
    response = client.post("/confirmations", json={**BODY, "model_name": "gpt-fake"})

    assert response.status_code == 422


# 후보는 10개이므로 그 밖의 순위가 오지 않게 한다.
def test_wrong_rank():
    zero = client.post("/confirmations", json={**BODY, "final_rank": 0})
    eleven = client.post("/confirmations", json={**BODY, "final_rank": 11})

    assert zero.status_code == 422
    assert eleven.status_code == 422


# 색 이름은 식약처 표기(하양)만 받는다.
def test_wrong_color():
    response = client.post("/confirmations", json={**BODY, "read_color": "흰색"})

    assert response.status_code == 422


# 모양 이름은 식약처 표기(원형)만 받는다.
def test_wrong_shape():
    response = client.post("/confirmations", json={**BODY, "read_shape": "동그라미"})

    assert response.status_code == 422


# 사진은 한 면 또는 두 면 이라 1장이나 2장 뿐이다
def test_wrong_photo_count():
    response = client.post("/confirmations", json={**BODY, "photo_count": 3})

    assert response.status_code == 422


# 약 확정 내역은 최신 내역부터 오래된 순으로 한다. 테스트는 오래된 것 먼저 넣고 정렬을 안하는지 본다.
def test_newest_first(memory_engine):
    with Session(memory_engine) as session:
        old = Confirmation(
            model_name="gpt-test",
            photo_count=1,
            item_seq="old",
            final_rank=1,
            searched_imprint="A15",
        )
        new = Confirmation(
            model_name="gpt-test",
            photo_count=1,
            item_seq="new",
            final_rank=1,
            searched_imprint="A15",
        )
        save_confirmation(session=session, confirmation=old)
        save_confirmation(session=session, confirmation=new)

    with Session(memory_engine) as session:
        history = list_confirmations(session=session)

    assert history[0].item_seq == "new"


# 약 확정 내역이 50개만 오는지 테스트
def test_history_limit(memory_engine):
    with Session(memory_engine) as session:
        for _ in range(51):
            confirmation = Confirmation(
                model_name="gpt-test",
                photo_count=1,
                item_seq="1",
                final_rank=1,
                searched_imprint="A15",
            )
            save_confirmation(session=session, confirmation=confirmation)

    with Session(memory_engine) as session:
        history = list_confirmations(session=session)

    assert len(history) == 50


# 내역 화면은 서버에 저장된 약 확정 기록을 목록으로 받는다.
def test_history_api():
    saved = Confirmation(id=1, model_name="gpt-test", **BODY)

    with patch("app.routers.pills.list_confirmations", return_value=[saved]):
        response = client.get("/confirmations")

    assert response.status_code == 200
    assert response.json()[0]["item_seq"] == "1"


# 약사가 잘못 확정 누른것은 내역에서 삭제되어야 한다.
def test_delete_confirmation(memory_engine):
    with Session(memory_engine) as session:
        confirmation = Confirmation(model_name="gpt-test", **BODY)

        save_confirmation(session=session, confirmation=confirmation)
        delete_confirmation(session=session, confirmation_id=confirmation.id)

    with Session(memory_engine) as session:
        history = list_confirmations(session=session)

    assert history == []


# 없는 번호(이미 지운 기록 등)를 지우려고 하면 못 지운다.
def test_delete_missing(memory_engine):
    with Session(memory_engine) as session:
        is_deleted = delete_confirmation(session=session, confirmation_id=999)

    assert is_deleted is False


# 잘못 누른 확정 내역 기록 삭제시 204
def test_delete_api():
    with patch("app.routers.pills.delete_confirmation", return_value=True):
        response = client.delete("/confirmations/7")

    assert response.status_code == 204


# 없는 확정 내역 기록을 삭제하려고 하면 404
def test_delete_api_missing():
    with patch("app.routers.pills.delete_confirmation", return_value=False):
        response = client.delete("/confirmations/7")

    assert response.status_code == 404


# 약 확정 내역 기록에서 약 이름을 검색하면 검색한 약 확정 기록만 보여준다.
def test_history_name(memory_engine):
    with Session(memory_engine) as session:
        renal = Confirmation(model_name="gpt-test", item_name="레날민정", **BODY)
        tylenol = Confirmation(model_name="gpt-test", item_name="타이레놀정", **BODY)
        save_confirmation(session=session, confirmation=renal)
        save_confirmation(session=session, confirmation=tylenol)

    with Session(memory_engine) as session:
        history = list_confirmations(session=session, name="레날민")

    assert len(history) == 1
    assert history[0].item_name == "레날민정"


def test_history_api_name():
    with patch("app.routers.pills.list_confirmations", return_value=[]) as history:
        response = client.get("/confirmations", params={"name": "레날민"})

    assert response.status_code == 200
    assert history.call_args.kwargs["name"] == "레날민"
