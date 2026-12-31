from app.db import engine


# DB에러 메세지에 각인 검색 (사용자 입력)값이 들어가면 에러 로그에 새어 나간다.
def test_hides_parameters():
    assert engine.hide_parameters is True
