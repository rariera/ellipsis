# ellipsis

Reading-the-books fanfiction almost always includes passages from the
source books, but for copyright reasons the passages tend to get shortened with
ellipses ("He looked up at the sky and saw ... until the sky looked back"). This
generally fixes the copyright issue, but negatively impacts readability, which can
be especially frustrating if you already have the source book.

`ellipsis` takes a reading-the-books fic (as an epub) together with an epub of the source book,
finds the shortened quotes, recovers the missing text from the book, and writes out a
new epub with the quotes filled back in.

Fragments are matched on normalised text (case and punctuation folded, HTML tags
stripped), so quotes still match when the fic has retyped them with different
punctuation.

## Requirements

- Python 3
- [`EbookLib`](https://pypi.org/project/EbookLib/) and
  [`beautifulsoup4`](https://pypi.org/project/beautifulsoup4/)

```
pip install EbookLib beautifulsoup4
```

## Usage

```
python3 ellipsis.py [-v] [-p] [-e] <fic_epub> <book_epub>
```

The result is written beside the fic as `ellipsis_<fic_epub>`, keeping the fic's
title, author and identifier. An existing file of that name is never overwritten —
`_1`, `_2` and so on are appended instead.

```
python3 ellipsis.py fics/reading_the_truth.epub books/the_wandering_stone.epub
```

### Options

| Flag | Effect |
| `-v`, `--verbose` | Print the internal processing steps to stdout. Useful for seeing which quotes were matched and which weren't. |
| `-p`, `--punctuation` | Ignore punctuation when comparing short fragments (1–3 words). Punctuation is already ignored for longer ones. |
| `-e`, `--embedded` | Trust the fic's bold tags — see below. |

### Embedded mode (`-e`)

The hard part of the default path is guessing where a quote ends and the fic's own
narration begins, since both sit in the same paragraph. Some fics settle that for you
by marking their book quotes with `<b>` (or `<strong>`).

With `-e`, those tags are taken as the answer: bold text is book text, everything else
is the fic's. This makes lookups more accurate, and lets narration that interrupts a
quote be threaded back into the restored passage at the point it broke off. Two
consequences worth knowing:

- An ellipsis line with **no** bold is left exactly as it is. The markup acts as a
  filter as well as a locator, which suppresses the false positives that short
  fragments cause on the default path.
- A bold span with no ellipsis in it has no gap to fill, so it is left alone too.

Without the flag, none of this applies and the default estimation path is used, so
`-e` is worth trying on any fic that does use bold.

## Development

Unit tests cover the pure functions; integration tests cover everything that touches
epubs, against synthetic epubs built at test time.

```
pytest                      # everything
pytest test_unit.py         # pure functions only
pytest test_integration.py  # epub-dependent functions
```

With coverage:

```
python3 -m coverage run -m pytest test_unit.py test_integration.py
python3 -m coverage report --include="ellipsis.py,book_functions.py,search.py"
```

See [CLAUDE.md](CLAUDE.md) for a fuller tour of the modules, data structures and
matching logic.

## FAQs

**Will this work for reading-the-books fics spanning multiple books?**

Yes. You just need to use an epub with the corresponding anthology. If one doesn't
exist, you can create one from the separate epubs using epubmerge in calibre or
similar.
