from sqlmodel import Field, SQLModel

from app.db import engine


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


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)
