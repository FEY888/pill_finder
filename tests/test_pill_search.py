import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.models import Pill
from app.services.pill_search import has_both_imprints, search_pills, similar_keys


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


# 각인 검색에 아무것도 입력 안했을 때 이상한 약이 검색되지 않게 빈 값 돌려줌!
def test_empty_imprint(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="KD", print_back="분할선"))
        session.commit()

        pills = search_pills(session=session, imprint=" ")

    assert pills == []


# 약사가 대소문자까지 정확히 입력하면 그 약이 1등으로 나오게 하기
def test_exact_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15"))
        session.add(Pill(item_seq="2", print_front="a15"))
        session.commit()

        pills = search_pills(session=session, imprint="a15")

    assert pills[0].item_seq == "2"


# 정렬 되기전에 10개로 잘라버리는지? 10개 정렬 후에 잘 잘리는지? 테스트
def test_exact_not_cut(memory_engine):
    with Session(memory_engine) as session:
        for number in range(10):
            session.add(Pill(item_seq=str(number), print_front="A15"))
        session.add(Pill(item_seq="정답", print_front="a15"))
        session.commit()

        pills = search_pills(session=session, imprint="a15")

    assert pills[0].item_seq == "정답"
    assert len(pills) == 10


# 약 앞면 뿐만 아니라 뒷면에 각인이랑도 정확히 같은 약이 1등으로 되는지 테스트
def test_exact_back(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15"))
        session.add(Pill(item_seq="2", print_front="PV", print_back="a15"))
        session.commit()

        pills = search_pills(session=session, imprint="a15")

    assert pills[0].item_seq == "2"


# 각인이 같은 약이 여러 개 일 경우 사진에서 읽은 색이 맞는 약의 순번을 올린다.
def test_color_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", color_class1="하양"))
        session.add(Pill(item_seq="2", print_front="A15", color_class1="분홍"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", color="분홍")

    assert pills[0].item_seq == "2"


# 같은 약도 사진마다 색을 다르게 읽을 수 있어서, 찍힌 색 중 하나만 맞아도 색 점수를 줘야 한다.
def test_second_color(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", color_class1="하양"))
        session.add(Pill(item_seq="2", print_front="A15", color_class1="분홍"))
        session.commit()

        pills = search_pills(
            session=session, imprint="A15", color="갈색", second_color="분홍"
        )

    assert pills[0].item_seq == "2"


# 색이 틀려도 약이 사라지면 안됨(조명 때문에 ai가 색을 잘못 인식 할 수도 있기때문 예: 하양 -> 분홍)
def test_wrong_color(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", color_class1="하양"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", color="분홍")

    assert [pill.item_seq for pill in pills] == ["1"]


# 캡슐 약 색은 "노랑, 투명" 처럼 쉼표로 묶여 있어서 약사가 노랑 하나만 골라도 색 점수를 받아야 함.
def test_comma_color(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", color_class1="하양"))
        session.add(Pill(item_seq="2", print_front="A15", color_class1="노랑, 투명"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", color="노랑")

    assert pills[0].item_seq == "2"


# 앞뒤 색이 다른 약은 뒷면 색만 맞아도 색 점수 받게 하기
def test_back_color(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", color_class1="하양"))
        session.add(
            Pill(
                item_seq="2",
                print_front="A15",
                color_class1="하양",
                color_class2="분홍",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="A15", color="분홍")

    assert pills[0].item_seq == "2"


# 각인이 같은 약이 여러 개일 때, 사진에서 읽은 모양과 맞는 약을 우선 순위로 올린다.
# 모양도 색처럼 점수로만 활용하고 걸러내지 않는다(후보에서 빠질 수도 있기 떄문)
def test_shape_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", drug_shape="원형"))
        session.add(Pill(item_seq="2", print_front="A15", drug_shape="타원형"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", shape="타원형")
    assert pills[0].item_seq == "2"


# 같은 약도 사진마다 모양을 다르게 읽을 수 있어서 사진 중 모양이 맞으면 점수를 준다.
def test_second_shape(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", drug_shape="원형"))
        session.add(Pill(item_seq="2", print_front="A15", drug_shape="팔각형"))

        pills = search_pills(
            session=session, imprint="A15", shape="오각형", second_shape="팔각형"
        )

    assert pills[0].item_seq == "2"


# AI가 약 모양을 틀리게 읽어도 올바른 약이 후보에서 빠지면 안된다!
# 점수로만 활용! 걸러내지 않기!
def test_wrong_shape(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", drug_shape="원형"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", shape="타원형")

    assert [pill.item_seq for pill in pills] == ["1"]


# AI가 한쪽 각인을 잘못 읽어도 (A15 -> A1S) 반대쪽 면을 제대로 읽었으면 약을 찾아야 함.
# 글씨가 작은 각인은 틀리게 읽을 확률이 높은데 그렇다고 약이 후보에서 빠지면 안됨.
def test_second_imprint(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", print_back="B2"))
        session.commit()

        pills = search_pills(session=session, imprint="A1S", second_imprint="B2")

    assert [pill.item_seq for pill in pills] == ["1"]


# 앞뒤 각인을 둘다 옳게 읽은 경우가 한 면의 각인만 맞은 경우보다 위로 와야 한다.
def test_both_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", print_back="C3"))
        session.add(Pill(item_seq="2", print_front="A15", print_back="B2"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", second_imprint="B2")

    assert pills[0].item_seq == "2"


# 약을 볼 때 어느 면이 앞인지 뒤인지 알 수 없어서 앞 뒤를 바꿔 읽어도 두 각인이 다 맞으면 True
def test_swapped_side():
    pill = Pill(item_seq="1", print_front="B2", print_back="A15")

    assert has_both_imprints(pill=pill, typed="A15", second_typed="B2")


# 각인이 한 면만 맞는 경우 둘 다 맞는 경우보다 점수가 작아야 해서 한 면만 맞는 경우 추가 점수를 주면 안된다.
def test_one_match_only():
    pill = Pill(item_seq="1", print_front="B2", print_back="C3")

    assert not has_both_imprints(pill=pill, typed="A15", second_typed="B2")


# 어느 면을 먼저 찍어도 대소문자까지 일치하는 약이 1등이어야 한다.
def test_second_exact(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", print_back="M"))
        session.add(Pill(item_seq="2", print_front="a15", print_back="M"))
        session.commit()

        pills = search_pills(session=session, imprint="M", second_imprint="a15")

    assert pills[0].item_seq == "2"


# 한 면만 찍었을 때 각인이 없는 면(빈 글자)끼리 같다고 인식할 수 있는 문제(이상한 약이 1등이 될 수 있음)
def test_blank_second(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", print_back="분할선"))
        session.add(Pill(item_seq="2", print_front="a15", print_back="M"))
        session.commit()

        pills = search_pills(session=session, imprint="a15")

    assert pills[0].item_seq == "2"


# 각인에 적힌 로고는 식약처 데이터에 "마크"로 적혀 있어서, 한 면이 맞고 다른 면이 "마크"인 약을 위로 올린다(실제 약 사진으로 테스트해봄)
def test_logo_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="A15", print_back="C3"))
        session.add(Pill(item_seq="2", print_front="A15", print_back="마크"))
        session.commit()

        pills = search_pills(session=session, imprint="A15", second_imprint="MR")

    assert pills[0].item_seq == "2"


# AI가 각인의 .(점)을 놓쳐도 (D.W -> DW) 약을 찾아야 함.
def test_ignore_dot(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="D.W"))
        session.commit()

        pills = search_pills(session=session, imprint="DW")

    assert [pill.item_seq for pill in pills] == ["1"]


# AI가 점(.)을 무시하고 읽어도(D.W -> DW) 앞 뒤 두면이 다 맞는 약이 1등이어야 한다.
def test_dot_both_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="오답", print_front="DW", print_back="9"))
        session.add(Pill(item_seq="정답", print_front="D.W", print_back="5"))
        session.commit()

        pills = search_pills(session=session, imprint="DW", second_imprint="5")

    assert pills[0].item_seq == "정답"


# 캡슐 약은 뚜껑, 몸통 글자를 식약처가 한 칸에 붙여서 저장(Wal C49) - AI가 Wal, C49로 나눠 읽어도 약을 찾게 한다.
def test_joined_imprint(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="Wal C49"))
        session.commit()

        pills = search_pills(session=session, imprint="Wal", second_imprint="C49")

    assert [pill.item_seq for pill in pills] == ["1"]


# 캡슐 약을 거꾸로 놓고 찍으면 AI가 C49, Wal 순으로 읽지만 순서가 바뀌어도 해당 약을 찾아야 한다.
def test_joined_swapped(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="Wal C49"))
        session.commit()

        pills = search_pills(session=session, imprint="C49", second_imprint="Wal")

    assert [pill.item_seq for pill in pills] == ["1"]


# AI가 캡슐을 뒤집어 C49, Wal 순서로 읽어도 C49만 있는 약보다 Wal C49가 위에 와야 한다.
def test_joined_swapped_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="C49"))
        session.add(Pill(item_seq="2", print_front="Wal C49"))
        session.commit()

        pills = search_pills(session=session, imprint="C49", second_imprint="Wal")

    assert pills[0].item_seq == "2"


# 두 각인을 붙여서 맞은 약은 글자 하나만 맞은 약보다 위에 와야 한다.
def test_joined_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="C49"))
        session.add(Pill(item_seq="2", print_front="Wal C49"))
        session.commit()

        pills = search_pills(session=session, imprint="Wal", second_imprint="C49")

    assert pills[0].item_seq == "2"


# 캡슐 약 뿐만 아니라 정제 약 뒷면도 (MOK 5)같은 경우 붙여서 읽게 해서 순위를 올린다.
def test_joined_back(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="XY", print_back="5"))
        session.add(Pill(item_seq="2", print_front="AB", print_back="MOK 5"))
        session.commit()

        pills = search_pills(session=session, imprint="MOK", second_imprint="5")

    assert pills[0].item_seq == "2"


# 식약처는 로고를 '마크'라는 글자로 적는다('마크 ELT')
# 약사도 AI도 실물 약에 보이는 글자(ELT)만 적으므로 글자만으로도 찾아야 한다.
def test_ignores_logo_word(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="마크 ELT"))
        session.commit()

        pills = search_pills(session=session, imprint="ELT")

    assert [pill.item_seq for pill in pills] == ["1"]


# 보통 마크 + 각인글자 있으면 각인글자만 검색하면되는데 마크까지 검색란에 적는 경우가 있을 수 있다
# => DB와 검색 둘다 마크를 지워서 검색하게 한다.
def test_typed_logo_word(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="마크 ELT"))
        session.commit()

        pills = search_pills(session=session, imprint="마크ELT")

    assert [pill.item_seq for pill in pills] == ["1"]


# 실물로 N만 있는 약이랑 마크 + N 약이 있을 경우 검색할 때 둘다 후보에 들어와야하고 실물 N의 점수가 더 높아야 한다.
def test_logo_word_after(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="마크 N"))
        session.add(Pill(item_seq="2", print_front="N"))
        session.commit()

        pills = search_pills(session=session, imprint="N")

    assert [pill.item_seq for pill in pills] == ["2", "1"]


# 앞(`마크 ELT`)·뒤(`25`)를 두 장으로 다 맞게 읽어도, `마크` 때문에 두 면 점수를 못 받으면 `25`만 맞은 약과 동점이 된다.
# 그래서 두 면을 비교할 때도 `마크`를 지운다.
def test_two_photos_logo(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="XY", print_back="25"))
        session.add(Pill(item_seq="2", print_front="마크 ELT", print_back="25"))
        session.commit()

        pills = search_pills(session=session, imprint="ELT", second_imprint="25")

    assert pills[0].item_seq == "2"


# 흔한 숫자 각인(`100`)이면 로고 약(`마크`/`100`)도 2점을 받는다 -> 캡슐 약의 붙인 각인이랑 동점이 되기때문에 붙인 각인의 점수를 더 줘서 1등으로 올린다.
def test_joined_win_logo(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="마크", print_back="100"))
        session.add(Pill(item_seq="2", print_front="Hanmi 100"))
        session.commit()

        pills = search_pills(session=session, imprint="Hanmi", second_imprint="100")

    assert pills[0].item_seq == "2"


# 마크 + 1 약은 로고 모양이 달라도 모두 로고 동일한 점수를 받아 동점이 된다
# => AI가 읽은 로고 글자를 식약처의 닮은 글자 목록에 있는 약이 높은 순위로 오게 한다.
def test_logo_letter_first(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="마크",
                print_back="1",
                mark_code_front_anal="CG",
            )
        )
        session.add(
            Pill(
                item_seq="2",
                print_front="마크",
                print_back="1",
                mark_code_front_anal="mR,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="w", second_imprint="1")

    assert pills[0].item_seq == "2"


# 로고 닮은 글자는 확실하지 않은 단서라 동점일 때만 쓴다. 단서가 다 맞는 경우가 로고 닮은 글자 일 때보다 점수가 더 높아 우선순위가 되어야 한다.
def test_logo_letter_tie_only(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="마크",
                print_back="1",
                color_class1="하양",
                mark_code_front_anal="mR,m,w",
            )
        )
        session.add(
            Pill(
                item_seq="2",
                print_front="마크",
                print_back="1",
                color_class1="분홍",
                mark_code_front_anal="CG",
            )
        )
        session.commit()

        pills = search_pills(
            session=session, imprint="w", second_imprint="1", color="분홍"
        )

    assert pills[0].item_seq == "2"


# 로고가 뒷면인 약도 있고, 약사가 숫자 면을 먼저 찍고 로고 면을 나중에 찍을 수 있어서 로고 글자가 나중에 찍은 사진과 뒷면에 있어도 위로 와야 한다.
def test_logo_letter_back(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="1",
                print_back="마크",
                mark_code_back_anal="CG",
            )
        )
        session.add(
            Pill(
                item_seq="2",
                print_front="1",
                print_back="마크",
                mark_code_back_anal="mR,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="1", second_imprint="w")

    assert pills[0].item_seq == "2"


# 명도파25 같이 십자 분할선 칸에 대각선으로 찍힌 글자(L, 1)는 읽는 순서가 정해져 있지 않았다.
# => 약사가 1 L 이런 식으로 타이핑해도 식약처가 저장한 L1 순서로 저장한 약을 찾아야 한다.
def test_spaced_swapped(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="분할선L분할선1분할선"))
        session.commit()

        pills = search_pills(session=session, imprint="1 L")

    assert [pill.item_seq for pill in pills] == ["1"]


# 붙여서 쓴 1L은 순서 뒤집어서(L1) 찾지 않는다. 2글자 각인을 뒤집어서 찾으면 다른 약 각인일 확률이 높아서(약 67%) 오답 약이 나온다.
# 순서를 바꿔 찾는 건 약사가 1 L 처럼 띄어 쓸 때만 찾게 한다.
def test_unspaced_not_swapped(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="L1"))
        session.commit()

        pills = search_pills(session=session, imprint="1L")

    assert pills == []


# 캡슐에서 AI가 고덱스 캡슐 GODEX의 G를 C로 읽어서 DB에 CODEX가 없어 일치하는 약이 0개가 나왔다.
# => 일치하는 약이 0개면 글자를 하나 바꿔서 정답이 최대한 후보에서 빠지지 않게 한다.
def test_similar_letter(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="GODEX마크"))
        session.commit()

        pills = search_pills(session=session, imprint="CODEX")

    assert [pill.item_seq for pill in pills] == ["1"]


# 헷갈리는 글자를 한번에 하나씩만 짝으로 바꾼다
def test_similar_keys():
    assert similar_keys(key="CODEX") == ["GODEX", "C0DEX"]


# 짝은 양쪽으로 바뀔 수 있어야 한다.(G -> C, C -> G)
def test_similar_keys_back():
    assert similar_keys(key="GODEX") == ["CODEX", "G0DEX"]


# 읽은 글자 그대로인 약이 진짜 있을 땐 글자를 바꿔 찾지 않는다.
def test_exact_no_similar(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="GODEX"))
        session.add(Pill(item_seq="2", print_front="CODEX"))
        session.commit()

        pills = search_pills(session=session, imprint="CODEX")

    assert [pill.item_seq for pill in pills] == ["2"]


# AI는 소문자로 읽는 경우도 있을 수 있어서 짝 표는 다 대문자라 대문자로 맞춘 뒤 바꿔야 찾을 수 있다.
def test_similar_lowercase(memory_engine):
    with Session(memory_engine) as session:
        session.add(Pill(item_seq="1", print_front="GODEX"))
        session.commit()

        pills = search_pills(session=session, imprint="codex")

    assert [pill.item_seq for pill in pills] == ["1"]


# 로고 면만 찍으면 AI는 로고를 글자로 읽는다. 식약처가 적어 둔 로고 닮은 글자 목록에 그 글자가 있으면 후보에 넣어야 한다.
def test_logo_letter_only(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="마크",
                print_back="1",
                mark_code_front_anal="mR,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="w")

    assert [pill.item_seq for pill in pills] == ["1"]


# 예를들어 N으로 약 찾았을 때 닮은 로고 글자 목록에 dN이 안에 N이 있다고 찾으면 이상한 약이 나온다.
def test_logo_letter_part(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="마크",
                print_back="1",
                mark_code_front_anal="dN,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="N")

    assert pills == []


# 로고 글자로 찾은 약은 점수를 더 받지 않는다. 각인이 진짜 W인 약이 로고 약보다 우선 순위로 와야 한다.
def test_letter_over_logo(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(item_seq="1", print_front="마크", mark_code_front_anal="mR,m,w")
        )
        session.add(Pill(item_seq="2", print_front="W"))
        session.commit()

        pills = search_pills(session=session, imprint="W")

    assert [pill.item_seq for pill in pills] == ["2", "1"]


# 약사가 빈 면을 먼저 찍고 로고 면을 나중에 찍는 경우 나중에 찍은 사진의 로고에도 닮은 로고 글자 목록안에서 찾도록 한다.
def test_logo_letter_second(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="1",
                print_back="마크",
                mark_code_back_anal="mR,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="", second_imprint="w")

    assert [pill.item_seq for pill in pills] == ["1"]


# 사진 두 장이면 같은 약이 글자(1)로도 로고 글자(w)로도 찾아진다. 후보 카드가 두 번 나오면 안 된다.
def test_logo_no_duplicate(memory_engine):
    with Session(memory_engine) as session:
        session.add(
            Pill(
                item_seq="1",
                print_front="마크",
                print_back="1",
                mark_code_front_anal="mR,m,w",
            )
        )
        session.commit()

        pills = search_pills(session=session, imprint="1", second_imprint="w")

    assert [pill.item_seq for pill in pills] == ["1"]
