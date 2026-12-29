import unicodedata
from types import SimpleNamespace

import pytest

from api.v1.news import _link_evidence
from domain.ticker_linking import LinkMatch, core_name, find_link, related_symbols

UNIVERSE = [
    ("CEO", "Công ty Cổ phần Tập đoàn C.E.O"),
    ("LAI", "Công ty Cổ phần Đầu tư Tương Lai"),
    ("TRA", "Công ty Cổ phần Traphaco"),
    ("HPG", "Công ty Cổ phần Tập đoàn Hòa Phát"),
    ("XDG", "Công ty Cổ phần Xây dựng"),
    ("VCB", "Ngân hàng TMCP Ngoại thương Việt Nam"),
]


def test_nvidia_headline_links_nothing() -> None:
    text = "Vụ bê bối của CEO Jensen Huang đặt tương lai Nvidia vào thế khó"
    assert related_symbols(text, UNIVERSE) == []


def test_common_phrase_core_name_is_not_evidence() -> None:
    assert related_symbols("Tương lai thị trường còn bất định", UNIVERSE) == []


def test_sector_words_do_not_create_links() -> None:
    text = "Ngành xây dựng, dược phẩm và bất động sản phục hồi"
    assert related_symbols(text, UNIVERSE) == []


def test_company_name_links_ticker() -> None:
    assert related_symbols("Hòa Phát công bố kết quả kinh doanh", UNIVERSE) == ["HPG"]


def test_standalone_uppercase_ticker_links() -> None:
    found = related_symbols("Cổ phiếu VCB tăng 2%; TRA đi ngang", UNIVERSE)
    assert sorted(found) == ["TRA", "VCB"]


def test_ticker_inside_word_or_lowercase_is_ignored() -> None:
    assert related_symbols("HPGX và hpg không phải mã", UNIVERSE) == []


def test_core_name_strips_legal_form() -> None:
    assert core_name("Công ty Cổ phần Tập đoàn Hòa Phát") == "hoa phat"
    assert core_name("Ngân hàng TMCP Ngoại thương Việt Nam") == "ngoai thuong"


def test_generic_organization_names_do_not_link_news() -> None:
    assert related_symbols(
        "Bộ Công Thương yêu cầu không để gián đoạn nguồn cung.",
        [("CTG", "Công ty Cổ phần Công Thương")],
    ) == []
    assert related_symbols(
        "Petrovietnam trong top 500 doanh nghiệp lớn nhất.",
        [("SSB", "Công ty Cổ phần Petrovietnam")],
    ) == []


def test_find_link_returns_the_words_the_reader_sees() -> None:
    names = dict(UNIVERSE)
    assert find_link("Cổ phiếu VCB tăng 2%", "VCB", names["VCB"]) == LinkMatch("ticker", "VCB")
    assert find_link("Lãi của Hòa  Phát, quý 3", "HPG", names["HPG"]) == LinkMatch("company_name", "Hòa  Phát")
    assert find_link("Lãi suất giảm", "HPG", names["HPG"]) is None


def test_find_link_handles_decomposed_unicode() -> None:
    text = unicodedata.normalize("NFD", "Hòa Phát báo lãi")
    match = find_link(text, "HPG", dict(UNIVERSE)["HPG"])
    assert match is not None
    assert unicodedata.normalize("NFC", match.matched_text) == "Hòa Phát"


def test_find_link_agrees_with_related_symbols() -> None:
    for text in ("Hòa Phát và VCB", "CEO Nvidia nói về tương lai", "Traphaco chia cổ tức", ""):
        expected = [code for code, name in UNIVERSE if find_link(text, code, name)]
        assert related_symbols(text, UNIVERSE) == expected


def test_link_evidence_prefers_headline_then_summary() -> None:
    article = SimpleNamespace(title="Hòa Phát báo lãi", summary="Hòa Phát và VCB cùng tăng")
    rows = _link_evidence(article, ["HPG", "TRA", "VCB"], dict(UNIVERSE))
    assert [(row["symbol"], row["matchType"], row["matchedText"], row["field"]) for row in rows] == [
        ("HPG", "company_name", "Hòa Phát", "headline"),
        ("TRA", None, None, None),
        ("VCB", "ticker", "VCB", "summary"),
    ]
    assert rows[0]["companyName"] == "Công ty Cổ phần Tập đoàn Hòa Phát"


def test_link_evidence_accepts_missing_summary_and_name() -> None:
    article = SimpleNamespace(title="HPG tăng", summary=None)
    assert _link_evidence(article, ["HPG"], {})[0]["matchType"] == "ticker"


EVERYDAY = [
    ("HCM", "Công ty Cổ phần Chứng khoán Thành phố Hồ Chí Minh"), ("HDB", "Ngân hàng TMCP Phát triển Thành phố Hồ Chí Minh"),
    ("SJC", "Công ty Cổ phần Sông Đà 1.01"), ("BOT", "Công ty Cổ phần BOT Cầu Thái Hà"), ("API", "Công ty Cổ phần Đầu tư Châu Á"),
    ("TOP", "Công ty Cổ phần Phân phối Top One"), ("ICT", "Công ty Cổ phần Viễn thông - Tin học Bưu điện"), ("LLM", "Tổng Công ty Lắp máy Việt Nam"),
    ("TTF", "Công ty Cổ phần Tập đoàn Kỹ nghệ Gỗ Trường Thành"), ("SSI", "Công ty Cổ phần Chứng khoán SSI"), ("DDN", "Công ty Cổ phần Đầu tư Đà Nẵng"),
]


@pytest.mark.parametrize("text", [
    "TP HCM đề xuất chi 3.000 tỷ đồng làm đường", "TP.HCM mở rộng metro", "Giá nhà tại Thành phố Hồ Chí Minh tăng", "Giá thuê ở TP. Hồ Chí Minh giảm",
    "Giá vàng SJC lập đỉnh", "Dự án BOT giao thông vướng mắc", "Ngân hàng mở API cho fintech", "TOP 20 doanh nghiệp lớn nhất",
    "Ngành ICT Việt Nam tăng trưởng", "Mô hình LLM mới của Google", "Giá khí TTF tại châu Âu tăng", "Cổ phiếu tại TP HCM được quan tâm",
    "Mã nguồn API mở", "Cổ phiếu ngành ICT hút tiền", "Đà Nẵng mở rộng cảng Liên Chiểu",
])
def test_everyday_words_that_are_also_tickers_do_not_link(text) -> None:
    assert related_symbols(text, EVERYDAY) == []


@pytest.mark.parametrize("text, expected", [
    ("Cổ phiếu HCM tăng trần", ["HCM"]), ("Chứng khoán HSC (HOSE: HCM) báo lãi", ["HCM"]), ("Lãi của HSC (mã HCM) tăng", ["HCM"]),
    ("Mã SJC bị hủy niêm yết", ["SJC"]), ("Cổ phiếu SSI, HCM và TTF tăng trần", ["HCM", "TTF", "SSI"]), ("Cổ phiếu HDB tăng", ["HDB"]),
    ("HDB và SSI dẫn đầu", ["HDB", "SSI"]), ("Gỗ Trường Thành báo lỗ", []), ("Kỹ nghệ Gỗ Trường Thành báo lỗ", ["TTF"]),
])
def test_the_same_tickers_link_when_the_text_says_it_is_a_stock(text, expected) -> None:
    assert related_symbols(text, EVERYDAY) == expected
