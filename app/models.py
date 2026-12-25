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
    mark_code_front: str | None = None
    mark_code_back: str | None = None
    mark_code_front_img: str | None = None
    mark_code_back_img: str | None = None
    mark_code_front_anal: str | None = None
    mark_code_back_anal: str | None = None
    edi_code: str | None = None
    line_front: str | None = None
    line_back: str | None = None
    leng_long: str | None = None
    leng_short: str | None = None
    thick: str | None = None


# 화면이 서버로 보내는 칸, table=True가 아니라서 DB 표는 아님.
class ConfirmationBase(SQLModel):
    photo_count: int
    item_seq: str = Field(index=True)
    item_name: str | None = None
    item_image: str | None = None
    edi_code: str | None = None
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


# 약사가 확정 누른 약 기록 표 (사진과 환자 정보는 저장X)
class Confirmation(ConfirmationBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    model_name: str
