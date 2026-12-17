import pytest
from pydantic import ValidationError

from app.schemas import PillFeatures


# AI가 식약처에 없는 색 이름("흰색")으로 답하면 DB의 "하양"과 같지 않아 색 점수가 에러 없이 0이 된다. 에러 발생시키기
def test_unknown_color():
    with pytest.raises(ValidationError):
        PillFeatures(imprint_front="A15", imprint_back=None, color="흰색", shape="원형")


# 식약처에 없는 모양 이름("동그라미")로 답하면 DB의 "원형"과 같지 않아 모양 점수가 에러 없이 0이 된다. 이것도 에러 발생시키기
def test_unknown_shape():
    with pytest.raises(ValidationError):
        PillFeatures(
            imprint_front="A15", imprint_back=None, color="하양", shape="동그라미"
        )
