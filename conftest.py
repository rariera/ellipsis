"""
Session-scoped fixtures that build synthetic (non-copyrighted) epubs for
integration testing and make them available across all test modules.
"""

import argparse
import ebooklib
from ebooklib import epub
import pytest

# ---------------------------------------------------------------------------
# Synthetic content definitions
# ---------------------------------------------------------------------------

BOOK_TITLE = "The Wandering Stone"
BOOK_AUTHOR = "Test Author"

# Each entry: (chapter_title, [paragraph, ...])
BOOK_CHAPTERS = [
    ("The Stone", [
        "The stone glowed with a faint blue light as Alex reached out to touch it for the very first time.",
        "He had never seen anything so strange in all his years of wandering the old familiar paths.",
        "The valley stretched out before him endless and utterly silent in the cool morning air.",
        "Something moved in the shadows at the edge of the treeline far below where he stood watching.",
        "Alex took a deep breath and steadied himself against the rough surface of the ancient wall.",
        "The light faded slowly as evening crept across the valley floor like a dark tide rising.",
        "He knew then that he would never be able to leave this place not while the stone remained.",
    ]),
    ("The Tower", [
        "Marina arrived at the tower just before dawn her footsteps quiet on the cold stone stairs.",
        "She carried nothing but a small lantern and the worn leather satchel she always kept close.",
    ]),
]

FIC_TITLE = "Reading The Wandering Stone"
FIC_AUTHOR = "Fic Author"

# Each entry: (start_fragment, end_fragment, book_chapter_idx, book_line_idx)
# These form fic ellipsis lines: "<start_fragment>...<end_fragment>."
# All seven reference BOOK_CHAPTERS[0], giving determine_chapter enough votes.
FIC_QUOTES = [
    ("The stone glowed with a faint blue light", "Alex reached out to touch it for the very first time", 0, 0),
    ("He had never seen anything so strange", "all his years of wandering the old familiar paths", 0, 1),
    ("The valley stretched out before him", "endless and utterly silent in the cool morning air", 0, 2),
    ("Something moved in the shadows", "at the edge of the treeline far below where he stood watching", 0, 3),
    ("Alex took a deep breath", "against the rough surface of the ancient wall", 0, 4),
    ("The light faded slowly", "evening crept across the valley floor like a dark tide rising", 0, 5),
    ("He knew then that he would never", "be able to leave this place not while the stone remained", 0, 6),
]

# Fic paragraphs for embedded mode: the same quotes, marked with bold tags the
# way a fic that flags its book quotes would write them. The last two share a
# paragraph, and the one before them is straddled — narration interrupting a
# single quote — so the grouping logic is exercised end to end.
EMBEDDED_FIC_PARAS = [
    f'"<b>{start} ... {end}.</b>" she read aloud.'
    for start, end, *_ in FIC_QUOTES[:4]
] + [
    '"<b>{} ...</b>" Mara paused, glancing up. "<b>... {}.</b>"'.format(
        FIC_QUOTES[4][0], FIC_QUOTES[4][1]),
    '"<b>{} ... {}.</b>" she read, then added, "<b>{} ... {}.</b>"'.format(
        FIC_QUOTES[5][0], FIC_QUOTES[5][1], FIC_QUOTES[6][0], FIC_QUOTES[6][1]),
]


# ---------------------------------------------------------------------------
# Epub building helpers
# ---------------------------------------------------------------------------

_XHTML = """\
<?xml version='1.0' encoding='utf-8'?>
<html xmlns="http://www.w3.org/1999/xhtml">
  <head/>
  <body>
<h1>{title}</h1>
{body}
</body>
</html>"""


def _xhtml(title, paragraphs):
    body = "\n".join(f"<p>{p}</p>" for p in paragraphs)
    return _XHTML.format(title=title, body=body).encode("utf-8")


def _build_epub(identifier, title, author, chapters):
    """chapters: list of (title, [paragraphs])"""
    book = epub.EpubBook()
    book.set_identifier(identifier)
    book.set_title(title)
    book.set_language("en")
    book.add_author(author)

    toc, spine = [], ["nav"]
    for i, (ch_title, paras) in enumerate(chapters):
        ch = epub.EpubHtml(title=ch_title, file_name=f"chap{i + 1:02d}.xhtml", lang="en")
        ch.set_content(_xhtml(ch_title, paras))
        book.add_item(ch)
        toc.append(ch)
        spine.append(ch)

    book.toc = toc
    book.spine = spine
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    return book


# ---------------------------------------------------------------------------
# Session-scoped path fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def book_epub_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("epubs") / "book.epub"
    epub.write_epub(str(path), _build_epub("book-001", BOOK_TITLE, BOOK_AUTHOR, BOOK_CHAPTERS))
    return path


@pytest.fixture(scope="session")
def fic_epub_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("epubs") / "fic.epub"
    intro = [("Introduction", ["Everyone gathered in the great hall as the book appeared on the table."])]
    quote_paras = [f"{start}...{end}." for start, end, *_ in FIC_QUOTES]
    reading = [("Reading Chapter One", quote_paras)]
    epub.write_epub(str(path), _build_epub("fic-001", FIC_TITLE, FIC_AUTHOR, intro + reading))
    return path


@pytest.fixture(scope="session")
def embedded_fic_epub_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("epubs") / "fic_embedded.epub"
    intro = [("Introduction", ["Everyone gathered in the great hall as the book appeared on the table."])]
    reading = [("Reading Chapter One", EMBEDDED_FIC_PARAS)]
    epub.write_epub(str(path), _build_epub("fic-002", FIC_TITLE, FIC_AUTHOR, intro + reading))
    return path


# ---------------------------------------------------------------------------
# Session-scoped loaded-object fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def book_epub(book_epub_path):
    return epub.read_epub(str(book_epub_path))


@pytest.fixture(scope="session")
def fic_epub(fic_epub_path):
    return epub.read_epub(str(fic_epub_path))


@pytest.fixture(scope="session")
def book_arrays(book_epub):
    from search import make_book_array
    return make_book_array(book_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT))


@pytest.fixture(scope="session")
def book_chapter_index(book_arrays):
    """Index of 'The Stone' chapter in book_arrays (robust to nav ordering)."""
    target = BOOK_CHAPTERS[0][1][0]
    for i, chapter in enumerate(book_arrays):
        if chapter and chapter[0] == target:
            return i
    pytest.fail("Could not locate 'The Stone' chapter in book_arrays")


@pytest.fixture(scope="session")
def fic_items(fic_epub):
    return list(fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT))


@pytest.fixture(scope="session")
def intro_item(fic_epub):
    for item in fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        if "chap01" in item.get_name():
            return item
    pytest.fail("chap01 not found in fic epub")


@pytest.fixture(scope="session")
def reading_item(fic_epub):
    for item in fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        if "chap02" in item.get_name():
            return item
    pytest.fail("chap02 not found in fic epub")


# ---------------------------------------------------------------------------
# Function-scoped utility fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def embedded_fic_epub(embedded_fic_epub_path):
    return epub.read_epub(str(embedded_fic_epub_path))


@pytest.fixture(scope="session")
def embedded_reading_item(embedded_fic_epub):
    for item in embedded_fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        if "chap02" in item.get_name():
            return item
    pytest.fail("chap02 not found in embedded fic epub")


@pytest.fixture
def args():
    return argparse.Namespace(verbose=False, punctuation=False, embedded=False)


@pytest.fixture
def embedded_args():
    return argparse.Namespace(verbose=False, punctuation=False, embedded=True)
