import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.models import Pill
from app.services.pill_search import search_pills


@pytest.fixture
def memory_engine():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    return engine


# 앞이나 뒤의 각인이 같은 약만 찾는다.
def test_finds_match(memory_engine):

    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="TYLENOL"))
        session.add(Pill(item_seq="2", print_front="500", print_back="TYLENOL"))
        session.add(Pill(item_seq="3", print_front="GSEE1"))
        session.commit()

        pills = search_pills(session=session, imprint="TYLENOL")

    assert sorted([pill.item_seq for pill in pills]) == ["1", "2"]


# 맞는 각인이 없으면 빈 리스트
def test_no_match(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="TYLENOL"))
        session.add(Pill(item_seq="2", print_front="500", print_back="TYLENOL"))
        session.add(Pill(item_seq="3", print_front="GSEE1"))
        session.commit()

        pills = search_pills(session=session, imprint="XYZ")

    assert pills == []
