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


# 대소문자 무시
def test_ignores_case(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="a15"))
        session.add(Pill(item_seq="2", print_front="A15"))
        session.commit()

        pills = search_pills(session=session, imprint="a15")

    assert sorted([pill.item_seq for pill in pills]) == ["1", "2"]


# 공백 무시
def test_ignores_space(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="Hanmi Lipidown 120"))
        session.commit()

        pills = search_pills(session=session, imprint="HanmiLipidown120")

    assert [pill.item_seq for pill in pills] == ["1"]


# 식약처에서 준 데이터에는 약 분할선도 글자처럼 포함시켜서 분할선은 각인이 아니고 약의 적힌 각인 그대로 검색해서 나오게 하기!(데이터 정제)
def test_ignores_split_word(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="V분할선16"))
        session.commit()

        pills = search_pills(session=session, imprint="V16")

    assert [pill.item_seq for pill in pills] == ["1"]


def test_empty_imprint(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="KD", print_back="분할선"))
        session.commit()

        pills = search_pills(session=session, imprint=" ")

    assert [pill.item_seq for pill in pills] == []
