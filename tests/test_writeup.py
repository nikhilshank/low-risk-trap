"""The write-up: two pages, and every number in it comes from results/."""
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("typst")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_writeup as writeup

SOURCE = writeup.TEMPLATE.read_text(encoding="utf-8")


def test_no_number_is_typed_into_the_paper():
    """Strip layout sizes, comments, code settings, formulas and names. No digit may be left in the text."""
    text = SOURCE.split("#align(center)[", 1)[1]              # everything before the title is page setup
    text = re.sub(r"(?m)//(?!www|low-risk|github).*$", "", text)
    for allowed in (r"\d*\.?\d+(pt|em|in|fr)\b", r"width: 100%", r"length: 100%", r"lighten\(\d+%\)", r"colspan: \d",
                    r"#?n\.\w+", r'"\w+", \[', r"\$ .*? \$", r"\\\$1 ", r"\\\$1 became", r"S&P 500", r"section 1"):
        text = re.sub(allowed, "", text)
    left = [line.strip() for line in text.splitlines() if re.search(r"\d", line)]
    assert not left, left


def test_paper_is_exactly_two_pages():
    assert len(writeup.compile_pages(format="png", ppi=40)) == 2


def test_verdict_rule():
    assert [writeup.verdict(12, .001), writeup.verdict(12, -.001), writeup.verdict(10, .001),
            writeup.verdict(5, -.001)] == ["Yes", "Partly", "Partly", "No"]
