from unittest.mock import patch

from scripts.download_pills import download_all_pills, trim_pill


def fake_page(total_count: int, item_seqs: list[str]) -> dict:
    items = [{"ITEM_SEQ": item_seq} for item_seq in item_seqs]
    return {"totalCount": total_count, "items": items}


def test_trim_next_pages():
    pages = [
        fake_page(total_count=501, item_seqs=["1"] * 500),
        fake_page(total_count=501, item_seqs=["2"]),
    ]
    with patch("scripts.download_pills.fetch_pill_page", side_effect=pages):
        pills = download_all_pills()

    assert pills[-1]["item_seq"] == "2"


def test_trim_fields():
    item = {"ITEM_SEQ": "202200407", "PRINT_BACK": "", "BIZRNO": "1068649891"}

    pill = trim_pill(item=item)

    assert pill["item_seq"] == "202200407"
    assert pill["print_back"] is None
    assert "bizrno" not in pill
