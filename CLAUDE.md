# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

`ellipsis` is a CLI tool that takes a "reading-the-books" fanfiction epub (where quoted book passages are shortened with ellipses) and the source book epub, then produces a new epub with the ellipsis quotes replaced by the full original text.

## Commands

Run the tool:
```
python3 ellipsis.py <fic_epub> <book_epub> [-v] [-p] [-e]
```
- `-v` / `--verbose`: print internal processing steps to stdout
- `-p` / `--punctuation`: ignore punctuation in fragment comparisons
- `-e` / `--embedded`: handle the embedded case by trusting the fic's bold tags (see "Embedded mode" below)

The output epub is written beside the fic as `ellipsis_<fic_epub>` (`get_ellipsis_filename`), never overwriting an existing file — it appends `_1`, `_2` and so on instead.

Run the whole suite:
```
pytest
```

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

## Testing approach

`test_unit.py` covers pure functions without any epub I/O. `test_integration.py` covers epub-dependent functions (`prepare_ebooks`, `make_book_array`, `do_book_binding`, `determine_chapter`, `do_ellipses`, `copy_chapter`, `process_chapters`).

`conftest.py` also builds a bold-marked fic (`EMBEDDED_FIC_PARAS`, `embedded_reading_item`) for the `-e` path, plus an `embedded_args` fixture.

Integration tests use **synthetic epubs built at test time** (`conftest.py`). The synthetic epubs use invented content ("The Wandering Stone") with the same structural properties needed to exercise the code. Do not replace the synthetic fixtures with real epubs containing copyrighted text.

Some fic epubs use plain `<p>` tags rather than `<p class=...>`, which is why the paragraph-detection regex in `ellipsis.py` uses `r"[<]p\b"` (a raw string — `\b` in a plain Python string is a backspace character, not a word boundary).

## Local-only files

`css/` holds calibre-extracted `stylesheet.css` and `nav.css`. It is deliberately untracked (listed in `.gitignore`) and kept only for reference — no code reads it, and the output epub currently ships no stylesheet at all, so the `class="calibre1"`-style attributes carried over from the fic resolve to nothing in the result. See the "Figure out getting ebooklib css working" TODO at the top of `ellipsis.py`.

## Architecture

### Module responsibilities

**`ellipsis.py`** — entry point and main logic. Drives the two-pass processing per chapter: first `determine_chapter()` runs a dry-pass over all ellipsis lines to vote on which book chapter this fic chapter corresponds to (exits early once the leader reaches ≥10 votes), then `do_ellipses()` does the real pass substituting each ellipsis line with the recovered full text.

**`book_functions.py`** — epub I/O and XHTML parsing. `parse_xhtml()` is a custom tag-boundary scanner (not a full HTML parser) that returns a flat list of strings, each one being the complete content between an opening tag and its matching closing tag. `prepare_ebooks(fic_filename, book_filename, args)` loads both epubs and returns the fic's XHTML items and the book's `BookArrays`; `args` is passed through to `make_book_array` so pre-cleaning uses the correct punctuation setting. It also matches the book's quote marks to the fic's: when nearly all of the fic's double or single marks are straight (`quote_style`, `STRAIGHT_SHARE`), `make_book_array` straightens the book's curly ones of that kind (`straighten_quotes`), so restored text doesn't mix `"` with `“”`. Only the raw text changes: every comparison already treats the two alike. A fic that uses curly marks is left alone; a book with straight marks under a curly fic isn't converted.

**`search.py`** — text search. `make_book_array(htmls, args)` converts the book epub into a `BookArrays` object holding raw paragraphs plus pre-cleaned versions of every line (computed once at load time). `lookup_fragments(args, fragment, arrays, preferred_chapter=None)` searches these arrays for a fragment, in `"total"` mode for long fragments (>3 words) and `LOOKUP_TAGS_MODES` (punctuation kept) for short ones; it checks `preferred_chapter` first and returns immediately on a hit, falling back to a full scan on a miss.
- A match must **start on a word boundary** (so "he said" doesn't match inside "she said") but may **end mid-word** (fics drop letters: "think" for "thinking"). A plain substring test runs first and the boundary regex only on hits, since a lookbehind stops `re` using its fast literal scan.
- When nothing matches, `spaceless_lookup` tries again in `"total"` mode with the spaces removed (`find_spaceless`, still starting on a token), so "nonmortal" finds "non-mortal" and "pile up" finds "pileup". Being total mode, this second attempt also ignores case and quote style, which is what lets short fragments like `"who?"` find `“Who?”`.

`find_book_ellipsis(args, sentence, arrays)` catches a fic quoting a line whose ellipsis is the **book's own** (`"But..." Annabeth spoke.` for `“But . . .” Annabeth spoke.`), where nothing was cut. It compares the whole sentence against the book's paragraphs that contain an ellipsis (`book_ellipsis_lines`, cached on a `BookArrays`), in total mode with each ellipsis kept as `ELLIPSIS_MARK` (`clean_ellipses`), so the book must have an ellipsis in the same places and a real gap can't pass for one.

`clean_fragment()` normalises text for comparison with configurable modes: `"total"` (lowercase, strip all punctuation), `"tags"` (strip HTML tags), `"punc"` (keep punctuation), `"case"` (strip non-alphanum but preserve case), `"hyphens"` (hyphens to spaces). Hyphens become spaces whenever punctuation is stripped too, so "Half-Blood" and a fic's "Half Blood" clean the same. `"punc"` text is never changed that way: it's output, or split into words that must line up with the book's. Line breaks inside a paragraph (some books hard-wrap their text) are spaces in every mode.

### Core data structures

- `book_arrays`: `BookArrays` — behaves like `list[list[str]]` via `__getitem__`/`__iter__`/`__len__` (so `book_arrays[chapter][line]` gives raw text as before), but also exposes pre-cleaned versions of every line for fast lookup: `.total`, `.tags` (`LOOKUP_TAGS_MODES`), `.spaceless` (total with spaces removed) and `.spaceless_chapters` (each chapter's spaceless lines in one string, to rule a chapter out in one test)
- `instances`: `list[list[tuple[int, int]]]` — one inner list per fragment; each entry is `(chapter_index, line_index)` pointing into `book_arrays`. `instances[0]` is the start fragment, `instances[-1]` is the finish fragment, and `instances[1:-1]` are any middle fragments.
- `prev`: `[chapter: int, line: int, word_pos: int]` — position of the last word of the previous matched quote, used to narrow candidates for the next one. `word_pos` indexes the line's pieces (see `split_pieces` under Fragment trimming), not its space-separated words.

### Processing pipeline (per fic chapter)

1. `parse_xhtml(text)` → flat list of tag-bounded strings
2. `determine_chapter()` — dry-pass: for each ellipsis paragraph, call `get_fragments` → `get_instances` → `assemble_line`, tally the returned chapter indices, return the chapter index with ≥5 votes
3. `do_ellipses()` — real pass. A line whose ellipses are all the book's own (`find_book_ellipsis`) has nothing to fill: it's left as written, and skipped by the dry pass. Otherwise: same fragment/instance lookup, but calls `assemble_line` with the determined chapter index, then `trim_lines` to cut the recovered paragraph at the exact words matching the fragment boundaries
4. `get_tags(line)` returns the paragraph's open/close tags (without `<b>`/`</b>`). Bold is applied in the assembly step: if neither `start_embedded` nor `end_embedded` (the common case), the entire reconstructed line is wrapped in `<b>...</b>` since fic_pre and fic_post are themselves book text; if the embedded fallback fired for the start or end, only the recovered book portion is bolded and the fic narrative framing is left plain.

### Embedded mode (`-e` / `--embedded`)

Opt-in path for fics that mark their book quotes with `<b>` (or `<strong>`). The markup states which text is book text, so nothing has to be inferred. The default path is completely untouched by this flag and makes no bold-related assumptions of its own.

`do_ellipses` and `determine_chapter` both branch to embedded handling before any of the default fragment logic runs:

1. `split_bold_segments(args, line)` → `(is_bold, text, space_before)` segments. `space_before` records whether the source had whitespace at that boundary, so `stitch()` can rebuild the line without pushing the fic's punctuation off its quotes (`"<b>x</b>"`, not `" <b>x</b> "`). Bold spans separated only by punctuation or whitespace are merged, so a word bolded for emphasis inside a quote doesn't shatter the span.
2. `group_quote_units(segments, regex)` → ordered `("plain"|"quote", payload, narrations, space_before)` units. Consecutive bold spans are grouped into **one** quote unit when an ellipsis sits at the boundary between them (`straddles()` — either side marking the gap is enough): that's one quoted passage the fic interrupted with narration, so it gets a single joint lookup rather than two independent ones. Bold spans with no ellipsis at the boundary stay separate quotes.
3. `build_quote_sentence(spans, regex)` collapses the ellipses either side of a straddled boundary into the single gap they represent, then feeds the existing `get_fragments` → `get_instances` → `assemble_line` pipeline. Fragments here are pure book text, so lookups and `determine_chapter` votes are more accurate than on the default path, and `prev` advances across these lines.
4. `expand_quote` bolds the entire restored passage — inside a bold span there is no fic framing to leave plain, so the `start_embedded`/`end_embedded` estimates from `get_instances` are ignored and the `finish_found` branch collapses away.

Behavioural rules worth knowing:
- **An ellipsis line with no bold is left exactly as it is.** Bold is a filter as well as a locator, which suppresses the false-positive matches short fragments cause on the default path.
- A bold span with no ellipsis in it has no gap to fill, so it is left alone too. So is a quote whose ellipses are all the book's own (`find_book_ellipsis`); a quote mixing those with real gaps needs nothing special, since the book's ellipsis just becomes another middle fragment.
- If nothing in the paragraph was expanded, the original line is emitted verbatim, preserving its markup.
- Narration that interrupted a straddled quote is threaded back into the restored passage at the point it broke off, by `distribute_narrations()`: `span_tail()` takes the text running up to the interruption, `split_after_fragment()` locates its end inside the recovered text (via the existing `get_trim_parameters`), and the narration goes in there **raw** — quote marks and spacing included, since those are the very marks the fic used to close and reopen the quote, and inventing new ones would be guessing. The same rule applies at every group size, so narration never leaves the quote it belongs to and can't drift past a later quote in the same paragraph.
- If a narration can't be placed — the restored passage ends exactly where the quote broke off, leaving no second half to precede — it falls back to following what was restored. Nothing is dropped either way.
Because `get_instances` looks up *every* token, the middle spans of a group already have book positions (`instances[1:-1]`, which `filter_by_middle` also uses), which is what makes the threading possible without touching `trim_lines` or anything else the default path shares.

Lookup rules that only apply in embedded mode, since the bold settles which text is book text:
- **One-word pieces are searched for** (`get_fragments` blanks them on the default path) and kept only if they occur exactly once in the chapter (`drop_ambiguous_words`); otherwise they go back to `""`. Words are counted by `word_count`, which ignores punctuation-only words, so `'But - "'` is one word.
- **Long spans** are trusted when each end is either at least `MIN_CONFIDENT_WORDS` words or unique in the chapter (`is_confident_span`; see Instance selection).
- **A reworded start is searched for fuzzily.** When the start has words but none could be found while the finish was, the fic has reworded it ("savouring" for "savoring", "of term" for "of the term"). `find_fuzzy_start` searches back from the finish (at most `FUZZY_WINDOW` paragraphs, and never before `prev`, which in `prev`'s own paragraph means only the text after it) for the paragraph that matches the start's words best, in order and close together (`fuzzy_score`). The best is accepted only if it scores at least `FUZZY_MIN_SCORE`, beats the runner-up by `FUZZY_MIN_GAP`, the start has at least `FUZZY_MIN_WORDS` words, and the matched book text is `FUZZY_MIN_LENGTH` to `FUZZY_MAX_LENGTH` times as long as the start (the score already penalises a match spread too thin, but not one squeezed into too few words); the start fragment is then swapped for the book's own wording of the match, so trimming finds it exactly. `extend_over_tail` moves the end of the match over the book's version of any of the fic's last words that didn't match ("I marvelled." against "I marveled."), so they aren't repeated. If nothing passes, **the quote is left as the fic wrote it**: the guess from the finish or `prev` was never right on real fics, it skipped text or repeated the start. (`apply_fuzzy_start` does the search and swap for both paths; see below for the default path.)
- **When the fuzzy searches run:** whenever an end has words but no instance in the quote's chapter (`apply_fuzzy_start`, `apply_fuzzy_finish`). A shortened version that `get_instances` found in some other chapter doesn't count, since `choose_instances` would only discard it. The search uses the fic's own wording (the tokens as `get_fragments` gave them), not that shortened fragment.
- **A reworded finish is searched for fuzzily too**, the mirror image: when the start was found but the finish wasn't, `find_fuzzy_finish` searches forward from the start (at most `FUZZY_WINDOW` paragraphs; in the start's own paragraph only after the start fragment) with the same acceptance rules (`fuzzy_search`, shared by both). Both ends of the match move over the book's version of the fic's unmatched edge words (`extend_over_head`, `extend_over_tail`), so trimming cuts before the book's wording ("Dionysus’s" for the fic's "Dionysus'") and `prev` lands after it. If nothing passes, the quote is restored as before: to the end of the start's paragraph, with the fic's finish after it. `fuzzy_score` scores only the best run of consecutive matching blocks, so a stray match on a common word earlier in the paragraph ("“Underground,” he said. “Underground air always smells…") doesn't stretch the match.
- **`prev` after a shortened finish** (`settle_prev`): when `get_instances` could only find a shortened finish (it keeps the first words), the fic's wording differs and the quote runs on past the shortened part. The fic's remaining words are lined up with the book text that follows (`fuzzy_score`), and `prev` moves to where they end, so it isn't left inside text this quote already restored. If they don't line up (scoring under `FUZZY_MIN_SCORE`, or starting more than `SETTLE_MAX_SKIP` words on), `prev` moves to the end of the paragraph instead. Being precise matters because a next quote may start later in the same paragraph, and the fuzzy start search won't look before `prev`.

The default path runs the same fuzzy start and finish searches, through `apply_fuzzy_start` and `apply_fuzzy_finish` in `do_ellipses`, but without bold it can't know an unfound start or finish is book text rather than fic narration. So when the start search fails, `assemble_line` still guesses from the finish or `prev`, as before, and when the finish search fails, the fic's finish is kept as plain text (`finish_found`).

**Threshold calibration.** The fuzzy thresholds (`FUZZY_MIN_SCORE` 0.4, `FUZZY_MIN_GAP` 0.2, `FUZZY_MIN_WORDS` 3, `FUZZY_WINDOW` 40, `FUZZY_MIN_LENGTH` 0.75, `FUZZY_MAX_LENGTH` 4/3) were tuned on one Percy Jackson fic and checked on four more (two Percy Jackson, two Harry Potter), in both modes. On the first fic every wrong paragraph scored 0.33 or less and 30 of 33 right ones 0.44 or more, with lengths 0.80 to 1.17; 25 reworded finishes were all placed correctly, and narration on the default path scored 0.05 or less. On the other four, every accepted match (about 60, checked by hand) was right, with scores of 0.44 or more against wrong paragraphs' 0.22 or less, gaps of at least 0.22 and lengths of 0.75 to 1.22, and the default path accepted nothing `-e` didn't. A US-edition fic run against the UK book also gave 26 correct matches across spelling and wording differences ("mail" for "post"). The refusals worth knowing about: heavily rewritten bold text scores 0.32 or less and is rightly left as the fic wrote it, while a 3-word fragment with one unmatched edge word (length 0.67) is refused even at the right place, which isn't worth loosening the length rule for. To recheck on a new fic, run it with `-v`, with and without `-e`, and look at each `Fuzzy Start:` and `Fuzzy Finish:` line, the `Start Not Found:` refusals in `-e`, and any `Trim Not Found:` lines.

### Instance selection logic (`choose_instances`)

`get_fragments` returns all fragments (start, any middles, finish) as a flat list. A `""` at either end is an **open edge**: the quote runs on past the ellipsis. Punctuation-only pieces are skipped in the middle but become `""` at the edges, because the closing `"` in `Dirty rotten ..."` means the same as a bare trailing `...`. `get_instances` looks up each one and returns `(instances, effective_tokens, start_embedded, end_embedded)`. `start_embedded`/`end_embedded` are True when the embedded fallback fired **and** the matched sub-fragment is at least 3 words long (shorter sub-fragments are too ambiguous to reliably indicate an embedded boundary). Given those candidate instance lists:
0. `open_edge_anchors` — an open edge has no position of its own, so the nearest fragment inward that was found anchors that side; `trim_lines` still sees the `""` and takes that paragraph from its start or to its end
1. Filter all to the determined chapter index
2. `find_common_chapters` — keep only start/finish pairs that share a chapter
3. `filter_by_middle` — remove (start, finish) pairs that have no middle-fragment instance falling between them; falls back to unfiltered if all pairs are eliminated
4. `choose_by_proximity` — pick the start instance closest (from below) to the first finish instance that has a start at or before it (a finish no start precedes can't end the quote)
5. `choose_by_prev` — among remaining candidates, pick the instance closest to (and after) `prev`

A span longer than `MAX_UNCONFIRMED_SPAN` paragraphs is restored only when both ends are trustworthy (`is_confident_span`): at least `MIN_CONFIDENT_WORDS` words, or in embedded mode unique in the chapter. Otherwise `assemble_line` returns no match and the quote is left as written. (This replaced a hard cap that silently restarted long spans two paragraphs before the finish.)

### Fragment trimming (`trim_lines`, `assemble_line`)

`trim_lines` returns `(rest_of_first, intervening, prefix_of_end, prev_pos, edge_words)` where `edge_words = (start_end_word, end_start_word, finish_found)`:
- `start_end_word`: book's version of the last word of the start fragment (used to fix fic_pre's trailing punctuation)
- `end_start_word`: book's version of the first word of the finish fragment (used to fix fic_post's leading case/punctuation, e.g. "Try" → "try" when continuing mid-sentence)
- `finish_found`: True when the finish position was located in the book; when False, `fic_post` is kept as plain (non-bold) text rather than merged into the bold book expansion, to avoid duplicating text that the book expansion already covers

`assemble_line` propagates `edge_words` as its 4th return value; callers that don't need it use `_`.

Book lines are trimmed as **pieces**, not space-separated words: `split_pieces` splits at whitespace (including non-breaking spaces) *and* at hyphens and dashes, recording each joiner, and `join_pieces` rebuilds exactly what the book had. That lets a cut fall inside "too—Mr." or "lead.\xa0They" instead of dropping the whole word. At a cut:
- after a start fragment, the joiner is left off (the fic's own text stands there), but punctuation fastened on by a dash stays with its word (`attached_end`: the "—”" of "didn't—”");
- before a finish fragment, a dash joining it is kept as book text ("tourists—"), unless the fic's fragment opens with its own dash (`text_before`, `starts_with_dash`);
- blank spacer paragraphs between the ends are dropped rather than emitted as empty bold paragraphs;
- on a single line, the finish is only searched for after the start.

`locate_fragment` finds a fragment in a line by comparing **cleaned tokens**, not words (cleaning can add or remove spaces, e.g. "electric-blue" → two tokens, a bare `“` → none), allows the last token to be a prefix, and falls back to `find_spaceless`. `get_trim_parameters` and `get_end_start_pos` are both built on it; when it fails, `get_trim_parameters` returns `(first word holding the fragment's first token, last word)`, which leaves `rest_of_first` empty. That shouldn't happen in `trim_lines`, since the lookup already found the fragment in that paragraph, so `-v` prints `Trim Not Found:` when it does (`report_trim_miss`); on the first fic its only cause was a wrong instance choice. A finish that was never found in the book isn't reported: there's nothing to place.

`edge_words` hold two candidates per side (`edge_candidates`): the whole space-separated book word ("“Iris-messaging,”") then just the matched pieces ("Blood.”" when the fic split "Half-Blood"). `fix_edge_word` uses the first that matches the fic's edge word apart from case and punctuation. `fic_edges` gives the fic's own text either side of the gaps, dropping a punctuation-only edge since the book line carries its own.

## TODO

- **Decide whether the default path should bold restored text at all.** It wraps every restored line in `<b>` (see the pipeline above), but a fic that doesn't use `-e` may mark book text some other way (italics, quote marks, its own styling), or not at all, so the bold can clash with the fic's own convention. Lines the tool doesn't change, like book-ellipsis lines, are already left as written for this reason. Related: the emboldening TODO at the top of `ellipsis.py`.

- **Pick the right start when a short one matches twice after `prev`.** In *Understanding Leads to Change* (run against the US omnibus, `hpotter_omnibus.epub`), `Professor McGonagall ... noble to use them."` should start at "Professor McGonagall flinched", right after the previous quote, but now starts a paragraph later at "said Professor McGonagall, sounding…": `choose_by_proximity` takes the start closest to the finish before `choose_by_prev` gets a say. Both are real matches; the later one only became visible once line breaks were treated as spaces.

- **Look into the 5 `Trim Not Found:` lines on *Reading Percy Jackson*** (against `01_The_Lightning_Thief.epub`), e.g. start "Hephaestus' kids" and finish "to the poodle." (that book line has straight quotes in a curly book). Same in both modes.

- **Restore quotes whose fragment runs across a paragraph break.** About 7 quotes in *Understanding Leads to Change* join the end of one book paragraph to the start of the next inside one fragment (`"What?" "Oh, of ... Agrippa or Ptolemy."`, `Ron groaned. A ... train?`). Lookups only search within a paragraph, so these are refused (`Start Not Found:`); the fuzzy search finds the right place but only part of the fragment (length 0.67).

The fics for these are AO3 HTML downloads kept beside the code, untracked: `Reading_Percy_Jackson.html`, `Reading_The_Lightning.html`, `The_Dark_Lords_Literary.html` (UK book: `hpotter_ps.epub`, despite its title) and `Understanding_Leads_to.html` (US book: `hpotter_omnibus.epub`). Convert them to epubs (one XHTML file per chapter, each with an `<h2>` heading) before running the tool. Don't commit them.
