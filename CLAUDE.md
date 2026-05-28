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

**`ellipsis.py`** — entry point and main logic. Drives the two-pass processing per chapter: first `determine_chapter()` runs a dry-pass over all ellipsis lines to vote on which book chapter this fic chapter corresponds to (exits early once the leader reaches ≥10 votes), then `do_ellipses()` does the real pass substituting each ellipsis line with the recovered full text.

**`book_functions.py`** — epub I/O and XHTML parsing. `parse_xhtml()` is a custom tag-boundary scanner (not a full HTML parser) that returns a flat list of strings, each one being the complete content between an opening tag and its matching closing tag. `prepare_ebooks(fic_filename, book_filename, args)` loads both epubs and returns the fic's XHTML items and the book's `BookArrays`; `args` is passed through to `make_book_array` so pre-cleaning uses the correct punctuation setting.

**`search.py`** — text search. `make_book_array(htmls, args)` converts the book epub into a `BookArrays` object holding raw paragraphs plus pre-cleaned `"total"`- and `"tags"`-mode versions of every line (computed once at load time). `lookup_fragments(args, fragment, arrays, preferred_chapter=None)` searches these arrays for a fragment, using regex for long fragments (>3 words) and substring for short ones; it checks `preferred_chapter` first and returns immediately on a hit, falling back to a full scan on a miss. `clean_fragment()` normalises text for comparison with configurable modes: `"total"` (lowercase, strip all punctuation), `"tags"` (strip HTML tags), `"punc"` (keep punctuation), `"case"` (strip non-alphanum but preserve case).

### Core data structures

- `book_arrays`: `BookArrays` — behaves like `list[list[str]]` via `__getitem__`/`__iter__`/`__len__` (so `book_arrays[chapter][line]` gives raw text as before), but also exposes `.total` and `.tags` attributes holding pre-cleaned versions of every line for fast lookup
- `instances`: `list[list[tuple[int, int]]]` — one inner list per fragment; each entry is `(chapter_index, line_index)` pointing into `book_arrays`. `instances[0]` is the start fragment, `instances[-1]` is the finish fragment, and `instances[1:-1]` are any middle fragments.
- `prev`: `[chapter: int, line: int, word_pos: int]` — position of the last word of the previous matched quote, used to narrow candidates for the next one

### Processing pipeline (per fic chapter)

1. `parse_xhtml(text)` → flat list of tag-bounded strings
2. `determine_chapter()` — dry-pass: for each ellipsis paragraph, call `get_fragments` → `get_instances` → `assemble_line`, tally the returned chapter indices, return the chapter index with ≥5 votes
3. `do_ellipses()` — real pass: same fragment/instance lookup, but calls `assemble_line` with the determined chapter index, then `trim_lines` to cut the recovered paragraph at the exact words matching the fragment boundaries
4. `get_tags(line)` returns the paragraph's open/close tags (without `<b>`/`</b>`). Bold is applied in the assembly step: if neither `start_embedded` nor `end_embedded` (the common case), the entire reconstructed line is wrapped in `<b>...</b>` since fic_pre and fic_post are themselves book text; if the embedded fallback fired for the start or end, only the recovered book portion is bolded and the fic narrative framing is left plain.

### Instance selection logic (`choose_instances`)

`get_fragments` returns all fragments (start, any middles, finish) as a flat list. `get_instances` looks up each one and returns `(instances, effective_tokens, start_embedded, end_embedded)`. `start_embedded`/`end_embedded` are True when the embedded fallback fired **and** the matched sub-fragment is at least 3 words long (shorter sub-fragments are too ambiguous to reliably indicate an embedded boundary). Given those candidate instance lists:
1. Filter all to the determined chapter index
2. `find_common_chapters` — keep only start/finish pairs that share a chapter
3. `filter_by_middle` — remove (start, finish) pairs that have no middle-fragment instance falling between them; falls back to unfiltered if all pairs are eliminated
4. `choose_by_proximity` — pick the start instance closest (from below) to the first finish instance
5. `choose_by_prev` — among remaining candidates, pick the instance closest to (and after) `prev`

### Fragment trimming (`trim_lines`, `assemble_line`)

`trim_lines` returns `(rest_of_first, intervening, prefix_of_end, prev_pos, edge_words)` where `edge_words = (start_end_word, end_start_word, finish_found)`:
- `start_end_word`: book's version of the last word of the start fragment (used to fix fic_pre's trailing punctuation)
- `end_start_word`: book's version of the first word of the finish fragment (used to fix fic_post's leading case/punctuation, e.g. "Try" → "try" when continuing mid-sentence)
- `finish_found`: True when the finish position was located in the book; when False, `fic_post` is kept as plain (non-bold) text rather than merged into the bold book expansion, to avoid duplicating text that the book expansion already covers

`assemble_line` propagates `edge_words` as its 4th return value; callers that don't need it use `_`.

`get_trim_parameters` skips leading fragment words that clean to empty (e.g. a bare `"` or `'`) before anchoring the search. Without this, fragments starting with a quote character would always fall back to `from_pos = end of line`, producing an empty `rest_of_first`.
