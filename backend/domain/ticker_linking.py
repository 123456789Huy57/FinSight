"""Link news text to listed Vietnamese tickers.

Rule: "not sure -> no link". A ticker is linked only when
  (1) the exact upper-case ticker appears as a standalone token, or
  (2) the distinctive core of the company name appears as whole words.
The core name is the company name with legal-form and generic sector words
removed (e.g. "Công ty Cổ phần Tập đoàn Hòa Phát" -> "hoa phat"). A core
that is a common Vietnamese phrase ("tuong lai", "phat trien") or too short
is never used as evidence.
"""

import re
from dataclasses import dataclass
from typing import Literal

from domain.text import normalize_vi

GENERIC_TICKER_TOKENS = {
    "AI", "CEO", "CFO", "CTO", "COO", "GDP", "IPO", "USD", "EUR", "ETF",
    "FED", "FTSE", "PMI", "CPI", "FDI", "ODA", "VND", "M&A", "ESG", "EPS",
    "ROE", "ROA", "PMP", "PMW",
}

# Legal-form and generic words stripped from a company name before matching.
NAME_STOPWORDS = (
    "tong cong ty", "cong ty co phan", "cong ty tnhh", "cong ty", "co phan",
    "ctcp", "tap doan", "ngan hang tmcp", "ngan hang thuong mai co phan",
    "ngan hang", "tmcp", "dau tu", "xay dung", "phat trien", "thuong mai",
    "dich vu", "san xuat", "bat dong san", "duoc pham", "tai chinh",
    "chung khoan", "viet nam", "group", "corporation", "corp", "jsc",
    "joint stock company", "holdings", "company", "cong thuong",
)

# Core names that are ordinary phrases and must never count as evidence.
COMMON_PHRASES = {
    "tuong lai", "phat trien", "dau tu", "xay dung", "thuong mai", "dich vu",
    "bat dong san", "duoc pham", "ngan hang", "tai chinh", "viet nam",
    "kinh doanh", "san xuat", "cong nghe", "nang luong", "thuc pham",
    "xuat nhap khau", "van tai", "dau khi", "dien luc", "nong nghiep",
    "hang khong", "bao hiem", "chung khoan", "the gioi", "quoc te",
    "sai gon", "ha noi", "mien nam", "mien bac", "thanh cong", "hung thinh",
    "an phat", "phu cuong", "tan phu", "hoa binh", "petrovietnam",
}
MIN_CORE_LEN = 6


def core_name(name: str | None) -> str:
    text = normalize_vi(name).replace(".", "")
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    for word in sorted(NAME_STOPWORDS, key=len, reverse=True):
        text = re.sub(rf"(?<![a-z0-9]){re.escape(word)}(?![a-z0-9])", " ", text)
    return " ".join(text.split())


def _usable_core(core: str) -> bool:
    return len(core) >= MIN_CORE_LEN and core not in COMMON_PHRASES


@dataclass(frozen=True)
class LinkMatch:
    """The words in a text that made the matcher link a ticker."""

    match_type: Literal["ticker", "company_name"]
    matched_text: str


def _tokens(text: str) -> list[tuple[str, int, int]]:
    """Normalized a-z0-9 words with their [start, end) positions in the original text."""
    tokens: list[tuple[str, int, int]] = []
    word, start = "", 0
    for index, char in enumerate(text):
        plain = normalize_vi(char)
        if not plain and char.strip():
            continue  # combining mark: belongs to the previous letter
        for part in plain or " ":
            if part.isascii() and part.isalnum():
                if not word:
                    start = index
                word += part
            elif word:
                tokens.append((word, start, index))
                word = ""
    if word:
        tokens.append((word, start, len(text)))
    return tokens


def _find_link(text: str, tokens: list[tuple[str, int, int]], code: str, name: str | None) -> LinkMatch | None:
    upper = code.upper()
    if upper in GENERIC_TICKER_TOKENS:
        return None
    if re.search(rf"(?<![A-Za-z0-9]){re.escape(upper)}(?![A-Za-z0-9])", text):
        return LinkMatch("ticker", upper)
    core = core_name(name)
    if not _usable_core(core):
        return None
    words = core.split()
    for i in range(len(tokens) - len(words) + 1):
        window = tokens[i:i + len(words)]
        if [token[0] for token in window] == words:
            return LinkMatch("company_name", text[window[0][1]:window[-1][2]])
    return None


def find_link(text: str, code: str, name: str | None) -> LinkMatch | None:
    """Return why ``text`` links to ``code``, or None when it does not."""
    return _find_link(text, _tokens(text), code, name)


def related_symbols(text: str, symbols: list[tuple[str, str | None]]) -> list[str]:
    tokens = _tokens(text)
    return list(dict.fromkeys(
        code for code, name in symbols if _find_link(text, tokens, code, name)
    ))
