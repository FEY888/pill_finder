from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Pill(SQLModel, table=True):
    # ITEM_SEQ는 낱알마다 유일성이 보장되지 않아서 id를 pk로 둔다.
    id: int | None = Field(default=None, primary_key=True)
    item_seq: str = Field(index=True)
    item_name: str | None = None
    entp_name: str | None = None
    item_image: str | None = None
    print_front: str | None = None
    print_back: str | None = None
    drug_shape: str | None = None
    color_class1: str | None = None
    color_class2: str | None = None


# 약사가 확정 누른 약 내역 기록과 실사용 정확도를 재기 위한 테이블 (사진과 환자 정보는 저장하지 않음)
class Confirmation(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    model_name: str
    photo_count: int
    item_seq: str = Field(index=True)
    item_name: str | None = None
    first_rank: int | None = None
    final_rank: int
    read_imprint: str | None = None
    read_second_imprint: str | None = None
    read_color: str | None = None
    read_second_color: str | None = None
    read_shape: str | None = None
    read_second_shape: str | None = None
    searched_imprint: str
    searched_second_imprint: str | None = None
    searched_color: str | None = None
    searched_second_color: str | None = None
    searched_shape: str | None = None
    searched_second_shape: str | None = None
