# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

`ellipsis` is a CLI tool that takes a "reading-the-books" fanfiction epub (where quoted book passages are shortened with ellipses) and the source book epub, then produces a new epub with the ellipsis quotes replaced by the full original text.

## Commands

Run the tool:
```
python ellipsis.py <fic_epub> <book_epub> [-v] [-p]
```
- `-v` / `--verbose`: print internal processing steps to stdout
- `-p` / `--punctuation`: ignore punctuation in fragment comparisons

Run all unit tests:
```
pytest test_unit.py
```

Run a single test class or function:
```
pytest test_unit.py::TestGetFragments
pytest test_unit.py::TestGetFragments::test_splits_on_ellipsis_dots
```

Run integration tests:
```
pytest test_integration.py
```

Run the full suite with coverage:
```
python3 -m coverage run -m pytest test_unit.py test_integration.py && python3 -m coverage report --include="ellipsis.py,book_functions.py,search.py"
```

Note: `test_lookup.py` uses an older API signature (no `args` parameter) and is likely broken — use `test_unit.py` for active testing.

## Testing approach

`test_unit.py` covers pure functions without any epub I/O. `test_integration.py` covers epub-dependent functions (`prepare_ebooks`, `make_book_array`, `do_book_binding`, `determine_chapter`, `do_ellipses`, `copy_chapter`, `process_chapters`).

Integration tests use **synthetic epubs built at test time** (`conftest.py`). The synthetic epubs use invented content ("The Wandering Stone") with the same structural properties needed to exercise the code. Do not replace the synthetic fixtures with real epubs containing copyrighted text.

Some fic epubs use plain `<p>` tags rather than `<p class=...>`, which is why the paragraph-detection regex in `ellipsis.py` uses `r"[<]p\b"` (a raw string — `\b` in a plain Python string is a backspace character, not a word boundary).

## Architecture

### Module responsibilities

**`ellipsis.py`** — entry point and main logic. Drives the two-pass processing per chapter: first `determine_chapter()` runs a dry-pass over all ellipsis lines to vote on which book chapter this fic chapter corresponds to, then `do_ellipses()` does the real pass substituting each ellipsis line with the recovered full text.

**`book_functions.py`** — epub I/O and XHTML parsing. `parse_xhtml()` is a custom tag-boundary scanner (not a full HTML parser) that returns a flat list of strings, each one being the complete content between an opening tag and its matching closing tag. `prepare_ebooks()` loads both epubs and returns the fic's XHTML items and the book's paragraph arrays.

**`search.py`** — text search. `make_book_array()` converts the book epub into `arrays[chapter_index][line_index]` (plain text paragraphs). `lookup_fragments()` searches these arrays for a fragment, using regex for long fragments (>3 words) and substring for short ones. `clean_fragment()` normalises text for comparison with configurable modes: `"total"` (lowercase, strip all punctuation), `"tags"` (strip HTML tags), `"punc"` (keep punctuation), `"case"` (strip non-alphanum but preserve case).

### Core data structures

- `book_arrays`: `list[list[str]]` — `book_arrays[chapter][line]` is a plain-text paragraph
- `instances`: `list[list[tuple[int, int]]]` — one inner list per fragment; each entry is `(chapter_index, line_index)` pointing into `book_arrays`. `instances[0]` is the start fragment, `instances[-1]` is the finish fragment, and `instances[1:-1]` are any middle fragments.
- `prev`: `[chapter: int, line: int, word_pos: int]` — position of the last word of the previous matched quote, used to narrow candidates for the next one

### Processing pipeline (per fic chapter)

1. `parse_xhtml(text)` → flat list of tag-bounded strings
2. `determine_chapter()` — dry-pass: for each ellipsis paragraph, call `get_fragments` → `get_instances` → `assemble_line`, tally the returned chapter indices, return the chapter index with ≥5 votes
3. `do_ellipses()` — real pass: same fragment/instance lookup, but calls `assemble_line` with the determined chapter index, then `trim_lines` to cut the recovered paragraph at the exact words matching the fragment boundaries
4. `get_tags(line)` wraps each recovered line in the original paragraph's open/close tags plus `<b>`/`</b>`

### Instance selection logic (`choose_instances`)

`get_fragments` returns all fragments (start, any middles, finish) as a flat list. `get_instances` looks up each one and returns a list-of-lists in the same order. Given those candidate instance lists:
1. Filter all to the determined chapter index
2. `find_common_chapters` — keep only start/finish pairs that share a chapter
3. `filter_by_middle` — remove (start, finish) pairs that have no middle-fragment instance falling between them; falls back to unfiltered if all pairs are eliminated
4. `choose_by_proximity` — pick the start instance closest (from below) to the first finish instance
5. `choose_by_prev` — among remaining candidates, pick the instance closest to (and after) `prev`
