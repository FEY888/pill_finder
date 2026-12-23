import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import Confirmation
from app.services.confirmations import save_confirmation


@pytest.fixture
def memory_engine():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    return engine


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
