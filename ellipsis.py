#!/usr/bin/env python3

import os
import sys
import argparse
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re
import difflib

from book_functions import prepare_ebooks, get_heading, parse_xhtml, get_tag_action, do_book_binding
from search import lookup_fragments, clean_fragment, find_spaceless, find_book_ellipsis

"""
TODO Revisit the emboldening issues on the default path. -e/--embedded now covers fics that mark their book
quotes with bold tags, where the markup says outright which text is book text. Fics that don't mark quotes
still fall back to estimating those boundaries, and the bolding there is still kind of all over the place.

-> Niche, low priority: in embedded mode (-e), when the finish span of a quote isn't found in the book,
   even by the fuzzy finish search (find_fuzzy_finish, which places most reworded finishes),
   assemble_line runs the recovered text to the end of the book line and fic_post (the fic's own bold text)
   is then appended and bolded along with it. The result is two sentences run together, both presented as
   book text, and if the unfound text actually was in that line but failed to match, it duplicates.
   The default path guards against this with the finish_found branch; embedded mode drops that branch
   deliberately, since everything in a bold span is book text by assumption. Only shows up when a fic marks
   as a quote something the book doesn't contain.

TODO Revisit the ellipsis cases where nothing is changed - in cases where nothing is changed added, preserve the ellipsis in place instead of removing it.
(See where it does 'I could start at any moment in my short miserable life...')

TODO (second pass, after middle-fragment filtering): if start fragment is empty/weak, use a middle fragment as a positional anchor (like prev) to locate the end, then back up for context.

TODO When using calibre to download an anthology, the resultant epub doesn't work, but when downloading the fics separately and EpubMerging, it does.
Look into this.

-> See second instance in code example, an instance of a benign ellipsis sentence finding a match because the parts are too small - consider adding
a cap to these, so matches can only be found with ~2+ words in a fragment?
-> Re. the above, add a check for if fragments are 0-2/3 long and only the start matches, don't match those.

-> Short fragments can cause spurious cross-chapter matches: e.g. a fic line whose both fragments are short found a match in chapter 26 instead of chapter 0
   during real-epub testing. The determine_chapter vote should usually catch this, but short fragments that happen to match elsewhere can slip through.
   Consider an aggregate confidence score (e.g. total matched words across all fragments) as the acceptance threshold — two short fragments that together
   reach enough words could still be accepted, whereas a single short fragment alone would not. This is more flexible than a per-fragment minimum length.

-> Set a thing so that if there are more than ~10 matches in a chapter, but less than ~10% of them match valid stuff, then kind of pause the execution
and be like, do you want to continue? And have options. (Cos something's definitely off with the quotes being given, maybe an external addition of
funky brackets or something?)
Be like, less than ten percent of these were legit! Do you want to continue, or do you want to stop? And give an example of one of the fragments with
some options of common ways they might be failing. (E.g. weird added punctuation, wrong epub used to compare, quotes consistently too short, etc.)
   

-> Add a tag for works with only short fragments (where they would frequently fall into the ignored category) to alter length considerations to still
    cover most of the breadth of fragments.
-> Add a tag for ignoring speech marks and other extraneous punctuation, so that only alphanumeric characters and .,?! are considered.
-> Figure out getting ebooklib css working.
-> Revisit how deeply to go into tags so we don't lose whole-line markings of stuff like italics for quote lines.

-> Once the chapter has been properly determined, we could run all the searches first just on that determined chapter - we'd only have to do a complete
search if there's no valid fragment found in the chosen chapter.

"""


"""
Options to add:
-p - ignore punctuation (anything but A-Za-z).
-t --trim foo, for if there's something surrounding the fragments that needs pre-trimming since it won't be in the book arrays.
    Check both trimmed and untrimmed versions when doing this option, take the one with more fragments.
    foo = a regex string. Trim the first and last characters iff the character is in the regex provided.
-s --short, for if most of the given fragments will be 1-3 words long - if so, we'll change the settings when processing them.
"""



# Fuzzy start search (embedded mode, see find_fuzzy_start). Calibrated on one fic,
# where every wrong paragraph scored at most 0.33 and the right ones mostly 0.44+.
FUZZY_MIN_WORDS = 3     # shorter starts are too easy to match by accident
FUZZY_MIN_SCORE = 0.4   # best paragraph's score must reach this
FUZZY_MIN_GAP = 0.2     # ... and beat the runner-up by this much
FUZZY_WINDOW = 40       # paragraphs searched back from the finish
# The matched book text, in words, against the fic's start: the score already penalises
# a match spread too thin, and this also refuses one squeezed into too few words.
FUZZY_MIN_LENGTH = 0.75
FUZZY_MAX_LENGTH = 4 / 3
# Most book words settle_prev lets pass before the rest of a shortened finish lines up.
SETTLE_MAX_SKIP = 2
# Longest book span (in paragraphs) restored without confident fragments at both ends.
MAX_UNCONFIRMED_SPAN = 10
# Fewest words a fragment needs before its match is trusted to anchor a long span.
MIN_CONFIDENT_WORDS = 3

# The ellipsis marker as the fics write it: three or more dots, an ellipsis
# character, or spaced-out dots, optionally bracketed.
ELLIPSIS_REGEX = r"[ ]?[\[]?([.][.][.]+|…+|([.] )([.] )([.] )+)[\]]?[ ]?"

# One bold span. <strong> counts as bold: fics use the two interchangeably.
BOLD_SPAN_REGEX = re.compile(r"<(b|strong)\b[^>]*>(.*?)</\1\s*>", re.DOTALL | re.IGNORECASE)


def main():
    args = get_args()

    check_files(args)

    ellipsis_filename = get_ellipsis_filename(args.fic_filename)

    # fic_htmls, book_arrays are both lists
    output, fic_htmls, book_arrays = prepare_ebooks(args.fic_filename, args.book_filename, args)

    output, toc, spine = process_chapters(args, output, fic_htmls, book_arrays)

    do_book_binding(output, toc, spine, ellipsis_filename)

def get_args():
    parser = argparse.ArgumentParser(
        prog="ellipsis",
        description="Takes a reading-the-books fic and its complementary book, and generates an epub with the ellipsis quotes filled."
    )

    parser.add_argument("fic_filename")
    parser.add_argument("book_filename")
    parser.add_argument("-v", "--verbose", help="Show internal processing.", action="store_true")
    parser.add_argument("-p", "--punctuation", help="Ignore punctuation in short fragment comparisons (1-3 words). Punctuation is already ignored for longer fragments by default.", action="store_true")
    parser.add_argument("-e", "--embedded", help="Handle the embedded case: assume the fic marks book quotes with bold tags, and use those tags to decide what is book text rather than estimating it. Ellipsis lines with no bold are left untouched.", action="store_true")
    args = parser.parse_args()
    return args

def check_files(args):
    if not os.path.exists(args.fic_filename):
        print(f"Error: fic file {args.fic_filename} does not exist.", file=sys.stderr)
        exit(1)

    if not os.path.exists(args.book_filename):
        print(f"Error: book file {args.book_filename} does not exist.", file=sys.stderr)
        exit(1)

# The output epub goes beside the fic it came from, so the name it is checked
# against is the name it is actually written to.
def get_ellipsis_filename(path):
    path_dir, filename = os.path.split(path)
    name = os.path.splitext("ellipsis_" + filename)[0]

    num_to_add = 0

    final_filename = ""
    found = False
    while not found:
        if num_to_add == 0:
            candidate = name + ".epub"
        else:
            candidate = name + "_" + str(num_to_add) + ".epub"

        path_to_check = os.path.join(path_dir, candidate)

        if not os.path.exists(path_to_check):
            found = True
            final_filename = path_to_check
        else:
            num_to_add += 1

    return final_filename

def do_print(args, string):
    if args.verbose:
        print(string)

def process_chapters(args, book, fic_htmls, book_arrays):
    toc = []
    spine = ['nav']
    for item in fic_htmls:
        chapter = copy_chapter(args, item, book_arrays)

        book.add_item(chapter)
        toc.append(chapter)
        spine.append(chapter)

    return book, toc, spine

def copy_chapter(args, item, book_arrays):
    soup = BeautifulSoup(item.get_content(), 'html.parser')

    filename = item.get_name()
    heading = get_heading(soup, filename)
    innards = do_ellipses(args, item, book_arrays, soup)

    do_print(args, f"<<<<<<<<<<<<<<<<<<<< {heading} >>>>>>>>>>>>>>>>>>>>")

    chapter = epub.EpubHtml(title=heading, file_name=filename, lang='en')
    chapter.set_content(innards)
 

    return chapter


def _bold(text):
    return f"<b>{text}</b>" if text else ""


def fix_edge_word(args, text, book_word, index):
    """Swap the word at index for the book's version of it.

    The fic and the book often differ in case and punctuation at a quote's edges
    (e.g. the fic capitalises "Try" where the book continues mid-sentence with
    "try,"). Only swaps when the two words match apart from that.

    book_word may also be a sequence of candidates, tried in order (see edge_candidates).
    """
    if not book_word or not text:
        return text

    words = text.split()
    if not words:
        return text

    candidates = [book_word] if isinstance(book_word, str) else book_word
    for candidate in candidates:
        if candidate and clean_fragment(args, words[index], ["total"]) == clean_fragment(args, candidate, ["total"]):
            words[index] = candidate
            return " ".join(words)

    return text


def _assemble_split(args, book_arrays, instances, chapter, tokens,
                    fic_pre, fic_post, mid_fic_idxs, line, prev,
                    start_embedded, end_embedded):
    """Assemble a line that has fic narration between two book quotes.

    Each book-quote side is assembled independently using assemble_line with
    only its own anchor (start or finish).  The fic narration tokens are
    preserved between the two bolded book halves.

    Returns a single-element list (the assembled paragraph content) or None.
    """
    fic_narration = " ".join(tokens[i] for i in mid_fic_idxs)

    # Start half: use only the start fragment as anchor (no finish).
    mp1, _, _, ew1 = assemble_line(args, book_arrays, [instances[0], []], chapter,
                                   [tokens[0], ""], line, prev)
    sew1 = ew1[0] if ew1 is not None else None

    # End half: use only the end fragment as anchor (no start).
    mp2, _, _, ew2 = assemble_line(args, book_arrays, [[], instances[-1]], chapter,
                                   ["", tokens[-1]], line, prev)
    esw2 = ew2[1] if ew2 is not None else None

    if mp1 is None and mp2 is None:
        return None

    parts = []

    # --- Start half ---
    if mp1:
        r1, _, _ = mp1
        # Apply punctuation fix to fic_pre.
        fic_pre_disp = fix_edge_word(args, fic_pre, sew1, -1)
        if not start_embedded:
            text1 = " ".join(p for p in [fic_pre_disp, r1] if p)
            parts.append(_bold(text1))
        else:
            parts.append(" ".join(p for p in [fic_pre_disp, _bold(r1)] if p))
    elif fic_pre:
        # Start fragment not found — preserve the fic text as-is.
        parts.append(fic_pre)

    # --- Fic narration (not bold) ---
    if fic_narration:
        parts.append(fic_narration)

    # --- End half ---
    if mp2:
        r2, iv2, pe2 = mp2
        # Apply case/punctuation fix to fic_post first word.
        fic_post_disp = fix_edge_word(args, fic_post, esw2, 0)
        if not end_embedded:
            if not iv2:
                text2 = " ".join(p for p in [r2, fic_post_disp] if p)
                parts.append(_bold(text2))
            else:
                mid_b = [_bold(l) for l in iv2]
                last_text = " ".join(p for p in [pe2, fic_post_disp] if p)
                parts.append(" ".join(p for p in [_bold(r2)] + mid_b + [_bold(last_text)] if p))
        else:
            if not iv2:
                parts.append(" ".join(p for p in [_bold(r2), _bold(pe2), fic_post_disp] if p))
            else:
                mid_b = [_bold(l) for l in iv2]
                parts.append(" ".join(p for p in [_bold(r2)] + mid_b + [_bold(pe2), fic_post_disp] if p))
    elif fic_post:
        # End fragment not found — preserve the fic text as-is.
        parts.append(fic_post)

    result = " ".join(p for p in parts if p)
    return [result] if result else None


def stitch(pieces):
    """Join (text, space_before) pieces, keeping the spacing the fic itself used.

    Blanket-joining on spaces would push the fic's own punctuation off its quotes
    (turning "<b>text</b>" into " text "), so each boundary remembers whether the
    source had whitespace there.
    """
    result = ""
    for text, space_before in pieces:
        if not text:
            continue
        if result and space_before:
            result += " "
        result += text
    return result


def split_bold_segments(args, line):
    """Split a paragraph into (is_bold, text, space_before) segments on bold boundaries.

    Segment text is cleaned exactly as the default path cleans a whole line, so it
    is directly comparable with the book arrays.

    Bold spans separated only by punctuation or whitespace are merged into one
    span, so a word bolded for emphasis inside a quote doesn't shatter it.
    """
    raw = []
    position = 0
    for match in BOLD_SPAN_REGEX.finditer(line):
        if match.start() > position:
            raw.append((False, line[position:match.start()]))
        raw.append((True, match.group(2)))
        position = match.end()
    if position < len(line):
        raw.append((False, line[position:]))

    # Whitespace at a boundary is read off the source text with only tags removed,
    # since cleaning strips the very whitespace we need to record.
    segments = []
    pending_space = False
    for is_bold, text in raw:
        bare = re.sub(r"<[^<>]+>", "", text).replace("\xa0", " ").replace("\n", " ")
        cleaned = clean_fragment(args, text, ["punc", "tags"]).strip()

        if not cleaned and not is_bold:
            pending_space = pending_space or bare[:1].isspace() or bare[-1:].isspace()
            continue

        segments.append((is_bold, cleaned, pending_space or bare[:1].isspace()))
        pending_space = bare[-1:].isspace()

    merged = []
    for is_bold, text, space_before in segments:
        if is_bold and merged and merged[-1][0]:
            # Two bold spans with nothing at all between them.
            previous = merged.pop()
            merged.append((True, stitch([(previous[1], False), (text, space_before)]), previous[2]))
        elif (is_bold and len(merged) >= 2 and not merged[-1][0] and merged[-2][0]
                and not contains_alnum(merged[-1][1])):
            separator = merged.pop()
            previous = merged.pop()
            merged.append((True, stitch([(previous[1], False),
                                         (separator[1], separator[2]),
                                         (text, space_before)]), previous[2]))
        else:
            merged.append((is_bold, text, space_before))

    return merged


def has_ellipsis(text, regex):
    return re.search(regex, text) is not None


def ends_with_ellipsis(text, regex):
    return re.search(regex + "$", text) is not None


def starts_with_ellipsis(text, regex):
    return re.match(regex, text) is not None


def straddles(left, right, regex):
    """True when an ellipsis sits at the boundary between two bold spans.

    Either side marking the gap is enough — fics are inconsistent about whether
    they repeat the ellipsis when narration interrupts a quote.
    """
    return ends_with_ellipsis(left, regex) or starts_with_ellipsis(right, regex)


def group_quote_units(segments, regex):
    """Group segments into ordered ("plain"|"quote", payload, narrations, space_before) units.

    Consecutive bold spans whose boundary carries an ellipsis belong to one quoted
    passage that the fic interrupted with narration, so they are grouped into a
    single quote unit and looked up as one start/finish pair. Bold spans with no
    ellipsis at the boundary are separate quotes that happen to share a paragraph.
    """
    units = []
    index = 0
    while index < len(segments):
        is_bold, text, space_before = segments[index]

        if not is_bold:
            units.append(("plain", text, [], space_before))
            index += 1
            continue

        spans = [text]
        narrations = []
        while (index + 2 < len(segments)
                and not segments[index + 1][0] and segments[index + 2][0]
                and straddles(spans[-1], segments[index + 2][1], regex)):
            # Kept raw, with the fic's own spacing either side: those are the very
            # quote marks that close and reopen an interrupted quote, so putting
            # the narration back inside the passage needs them verbatim.
            narrations.append((segments[index + 1][1],
                               segments[index + 1][2],
                               segments[index + 2][2]))
            spans.append(segments[index + 2][1])
            index += 2

        units.append(("quote", spans, narrations, space_before))
        index += 1

    return units


def build_quote_sentence(spans, regex):
    """Join a quote unit's spans into one sentence for the fragment pipeline.

    The ellipses on either side of a straddled boundary are collapsed into the
    single gap they represent. Ellipses at the unit's outer edges are kept: a
    trailing one there means the quote runs on past the end of the fic's line.
    """
    if len(spans) == 1:
        return spans[0]

    parts = []
    for index, span in enumerate(spans):
        if index > 0:
            span = re.sub("^" + regex, "", span, count=1).strip()
        if index < len(spans) - 1:
            span = re.sub(regex + "$", "", span, count=1).strip()
        parts.append(span)

    return " ... ".join(part for part in parts if part)


def span_tail(span, regex):
    """The last ellipsis-separated piece of a span: the text running up to the
    point where the fic broke off."""
    pieces = [piece for piece in re.split(regex, span) if piece and contains_alnum(piece)]
    return pieces[-1].strip() if pieces else ""


def split_after_fragment(args, text, fragment):
    """Split restored book text just after fragment. None when it isn't found.

    get_trim_parameters falls back to the last word when nothing matches, which is
    also the one position with nothing left to split off, so both read as a miss.
    """
    pieces, joiners = split_pieces(text)
    _, end = get_trim_parameters(args, pieces, fragment.split(" "))
    end = attached_end(args, pieces, joiners, end)
    if end >= len(pieces) - 1:
        return None
    return join_pieces(pieces, joiners, 0, end + 1), join_pieces(pieces, joiners, end + 1)


def render_chunks(chunks):
    """Render (is_book, text, space_before) chunks, bolding only the book text."""
    return stitch([(_bold(text) if is_book else text, space_before)
                   for is_book, text, space_before in chunks])


def distribute_narrations(args, bodies, spans, narrations, regex):
    """Thread interior narration back into the restored passage where it interrupted.

    Returns one list of (is_book, text, space_before) chunks per paragraph, or None
    if any narration can't be placed — in which case the caller keeps the simpler
    behaviour of letting it follow the passage.
    """
    chunks = [[(True, body, False)] for body in bodies]

    # Narrations run in order, so each search starts where the last one landed.
    cursor_paragraph, cursor_chunk = 0, 0

    for index, narration in enumerate(narrations):
        anchor = span_tail(spans[index], regex)
        if not anchor:
            return None

        placed = False
        for paragraph_index in range(cursor_paragraph, len(chunks)):
            paragraph = chunks[paragraph_index]
            start = cursor_chunk if paragraph_index == cursor_paragraph else 0
            for position in range(start, len(paragraph)):
                is_book, text, space_before = paragraph[position]
                if not is_book:
                    continue
                split = split_after_fragment(args, text, anchor)
                if split is None:
                    continue
                before, after = split
                text_after, space_after = narration[0], narration[2]
                paragraph[position:position + 1] = [
                    (True, before, space_before),
                    (False, text_after, narration[1]),
                    (True, after, space_after),
                ]
                cursor_paragraph, cursor_chunk = paragraph_index, position + 2
                placed = True
                break
            if placed:
                break

        if not placed:
            return None

    return chunks


def expand_quote(args, book_arrays, chapter, prev, sentence, spans, narrations, regex):
    """Fill the gaps in one bold quote unit.

    Returns (paragraphs, prev). paragraphs is None when the quote couldn't be
    located in the book, in which case prev is returned untouched.
    """
    do_print(args, "")
    do_print(args, "===")
    do_print(args, f"Current Chapter: {chapter}")
    do_print(args, f"Quote: {sentence}")

    if find_book_ellipsis(args, sentence, book_arrays) is not None:
        # Its ellipses are the book's own: nothing was cut, so it stays as written.
        do_print(args, f"Book Ellipsis: {sentence}")
        return None, prev

    tokens = get_fragments(args, sentence, regex)
    do_print(args, f"Tokens: {tokens}")

    # The bold tags already told us this is book text, so the embedded fallback's
    # guesses about where book text starts and ends are ignored here.
    looked_up = tokens
    instances, tokens, _, _ = get_instances(args, tokens, book_arrays, chapter)
    effective = tokens
    tokens, instances = drop_ambiguous_words(tokens, instances, chapter)
    do_print(args, f"Instances: {instances}")

    if no_instances(instances[0]) and no_instances(instances[-1]):
        do_print(args, f"Not Found: {sentence}")
        return None, prev

    # The bold says the start is book text, so if it has words but none of them could
    # be found, the fic has reworded it. assemble_line would guess where the quote
    # begins from the finish or prev, and on real fics that guess skips text or
    # repeats the start in the book's words. Instead the start is looked for fuzzily
    # near the finish, and swapped for the book's own wording so trimming finds it
    # exactly; failing that, the quote is left as the fic wrote it.
    tokens, instances, start_missing = apply_fuzzy_start(args, book_arrays, tokens, instances, chapter, prev,
                                                         looked_up)
    if start_missing:
        do_print(args, f"Start Not Found: {sentence}")
        return None, prev
    tokens, instances = apply_fuzzy_finish(args, book_arrays, tokens, instances, chapter, looked_up)

    middle_parts, _, new_prev, edge_words = assemble_line(
        args, book_arrays, instances, chapter, tokens, sentence, prev)
    if middle_parts is None:
        return None, prev
    new_prev = settle_prev(args, book_arrays, new_prev, looked_up, effective)

    rest_of_first, intervening, prefix_of_end = middle_parts
    start_end_word, end_start_word, _ = edge_words if edge_words is not None else (None, None, False)

    fic_pre, fic_post = fic_edges(sentence, regex)

    fic_pre = fix_edge_word(args, fic_pre, start_end_word, -1)
    fic_post = fix_edge_word(args, fic_post, end_start_word, 0)

    # Everything inside a bold span is book text, so the whole restored passage is
    # bold — there is no fic framing here to leave plain.
    if not intervening:
        bodies = [" ".join(p for p in [fic_pre, rest_of_first, prefix_of_end, fic_post] if p)]
    else:
        bodies = ([" ".join(p for p in [fic_pre, rest_of_first] if p)]
                  + list(intervening)
                  + [" ".join(p for p in [prefix_of_end, fic_post] if p)])

    bodies = [body for body in bodies if body]
    if not bodies:
        return None, prev

    # Every interruption is threaded back into the passage at the point it broke
    # off, so narration never leaves the quote it belongs to.
    chunks = distribute_narrations(args, bodies, spans, narrations, regex) if narrations else None

    if chunks is None:
        chunks = [[(True, body, False)] for body in bodies]
        # No split point — the restored passage ends where the quote broke off, so
        # there is no second half for the narration to precede.
        chunks[-1].extend((False, text, lead_space) for text, lead_space, _ in narrations)

    paragraphs = [render_chunks(chunk) for chunk in chunks]
    paragraphs = [paragraph for paragraph in paragraphs if paragraph]
    if not paragraphs:
        return None, prev

    return paragraphs, new_prev


def fuzzy_score(frag_tokens, line_tokens):
    """How well frag_tokens appear in line_tokens: (score, first, last, head, tail).

    score is the share of the fragment's words found in order, scaled down when the
    matches are spread out, so a handful of common words scattered across a long
    paragraph doesn't pass for a match. Only the best run of consecutive matching
    blocks counts, so a stray match on a common word well before or after the real one
    ("Underground," he said. "Underground air always smells…") doesn't stretch it.
    first/last are the line-token indexes of the matched stretch; head and tail are how
    many of the fragment's own first and last words went unmatched.
    """
    blocks = [b for b in difflib.SequenceMatcher(None, frag_tokens, line_tokens, autojunk=False)
              .get_matching_blocks() if b.size]
    if not blocks:
        return 0.0, None, None, 0, 0
    size = len(frag_tokens)
    best = None
    for i in range(len(blocks)):
        matched = 0
        for j in range(i, len(blocks)):
            matched += blocks[j].size
            first, last = blocks[i].b, blocks[j].b + blocks[j].size - 1
            score = (matched / size) * (matched / max(last - first + 1, size))
            if best is None or score > best[0]:
                best = (score, first, last, blocks[i].a, size - (blocks[j].a + blocks[j].size))
    return best

# A piece that closes a clause, for lining the fic's last words up with the book's.
CLAUSE_END = re.compile(r"[,.;:!?…\"”’)]$")

def extend_over_tail(pieces, last_word, tail, fragment):
    """Move a fuzzy match's end over the book's version of the fic's unmatched last words.

    "I marvelled." against "I marveled." matches only up to "I"; ending there would
    leave the book's "marveled." to follow the fic's "marvelled.". When the fic's start
    ends a clause, the end moves to the book's next clause end, a few words at most
    ("all at once." → "all at the same time."); otherwise by the number of words left.
    """
    if tail <= 0:
        return last_word
    limit = min(len(pieces) - 1, last_word + tail + 3)
    if CLAUSE_END.search(fragment.rstrip()):
        for word in range(last_word + 1, limit + 1):
            if CLAUSE_END.search(pieces[word]):
                return word
    return min(len(pieces) - 1, last_word + tail)

# A fragment that opens a clause: its first letter, past any quote marks, is a capital.
CLAUSE_START = re.compile(r"""^[\s"“‘'(]*[A-Z0-9]""")

def extend_over_head(pieces, first_word, head, fragment):
    """Move a fuzzy match's start back over the book's version of the fic's unmatched
    first words, as extend_over_tail does for its last ones.

    "Dionysus' kids were…" against "Dionysus’s kids were…" matches from "kids"; starting
    there would leave the book's "Dionysus’s" before the fic's "Dionysus'". When the
    fic's finish opens a clause, the start moves back to the start of the book's clause,
    a few words at most; otherwise by the number of words left.
    """
    if head <= 0:
        return first_word
    if CLAUSE_START.search(fragment):
        for word in range(first_word - 1, max(0, first_word - head - 3) - 1, -1):
            if word == 0 or CLAUSE_END.search(pieces[word - 1]):
                return word
    return max(0, first_word - head)


def apply_fuzzy_start(args, book_arrays, tokens, instances, chapter, prev, originals=None):
    """Look for a start that has words but wasn't found, near the finish.

    Returns (tokens, instances, start_missing). When find_fuzzy_start finds the start,
    its token is swapped for the book's own wording, so trimming finds it exactly, and
    the start and finish are pinned to the matched paragraphs. start_missing is True
    when the start needed looking for and couldn't be found; each caller decides what
    that means (embedded mode leaves the quote alone, the default path guesses).

    An end needs looking for when it has words but no instance in the quote's chapter:
    get_instances may have found a shortened version of it elsewhere in the book, which
    choose_instances would only discard. For the same reason the search uses the fic's
    own wording, originals (the tokens as get_fragments gave them), not the shortened
    fragment get_instances left in tokens.
    """
    start_index, finish_index = open_edge_anchors(tokens, instances)
    if not tokens[start_index] or instances_in_chapter(instances[start_index], chapter):
        return tokens, instances, False
    found = None
    if instances_in_chapter(instances[finish_index], chapter):
        found = find_fuzzy_start(args, book_arrays, (originals or tokens)[start_index],
                                 instances[finish_index], chapter, prev)
    if found is None:
        return tokens, instances, True
    start, finish, book_text = found
    do_print(args, f"Fuzzy Start: {book_text!r} at {start}")
    tokens, instances = list(tokens), list(instances)
    tokens[start_index], instances[start_index] = book_text, [start]
    instances[finish_index] = [finish]
    return tokens, instances, False


def apply_fuzzy_finish(args, book_arrays, tokens, instances, chapter, originals=None):
    """Look for a finish that has words but wasn't found, after the start.

    Returns (tokens, instances). When find_fuzzy_finish finds it, its token is swapped
    for the book's own wording and both ends are pinned, as in apply_fuzzy_start.
    Otherwise nothing changes, and the quote is restored as before: to the end of the
    start's paragraph, with the fic's finish after it. Like apply_fuzzy_start, it looks
    when the finish has no instance in the quote's chapter, using originals' wording.
    """
    start_index, finish_index = open_edge_anchors(tokens, instances)
    if (not tokens[finish_index] or instances_in_chapter(instances[finish_index], chapter)
            or not instances_in_chapter(instances[start_index], chapter)):
        return tokens, instances
    found = find_fuzzy_finish(args, book_arrays, (originals or tokens)[finish_index], tokens[start_index],
                              instances[start_index], chapter)
    if found is None:
        return tokens, instances
    start, finish, book_text = found
    do_print(args, f"Fuzzy Finish: {book_text!r} at {finish}")
    tokens, instances = list(tokens), list(instances)
    tokens[finish_index], instances[finish_index] = book_text, [finish]
    instances[start_index] = [start]
    return tokens, instances


def fuzzy_search(args, book_arrays, fragment, places):
    """Score fragment against each of places and return the best match, if it's clear.

    places are (instance, anchor, offset): a paragraph to search, the instance found
    for the quote's other end, and the first piece searched (earlier text in that
    paragraph belongs to something else). The best is accepted only when the fragment
    has at least FUZZY_MIN_WORDS words, and the match is strong (FUZZY_MIN_SCORE),
    clearly ahead of the runner-up (FUZZY_MIN_GAP), and about as long as the fragment
    (FUZZY_MIN_LENGTH to FUZZY_MAX_LENGTH). Returns (instance, anchor, pieces, joiners,
    first_word, last_word, head, tail), with word indexes into pieces, or None.
    """
    frag_tokens = clean_fragment(args, fragment, ["total"]).split()
    if len(frag_tokens) < FUZZY_MIN_WORDS:
        return None

    scored = []
    for (chapter, line), anchor, offset in places:
        pieces, joiners = split_pieces(book_arrays[chapter][line])
        searched = pieces[offset:]
        score, first, last, head, tail = fuzzy_score(frag_tokens, clean_tokens(args, searched))
        if first is not None:
            scored.append((score, (last - first + 1) / len(frag_tokens),
                           ((chapter, line), anchor, pieces, joiners,
                            offset + token_to_word(args, searched, first),
                            offset + token_to_word(args, searched, last), head, tail)))
    if not scored:
        return None
    scored.sort(key=lambda entry: entry[0], reverse=True)
    score, length, match = scored[0]
    runner_up = scored[1][0] if len(scored) > 1 else 0.0
    if score < FUZZY_MIN_SCORE or score - runner_up < FUZZY_MIN_GAP:
        return None
    if not FUZZY_MIN_LENGTH <= length <= FUZZY_MAX_LENGTH:
        return None
    return match


def find_fuzzy_start(args, book_arrays, start_token, finish_instances, chapter, prev):
    """Find a start the fic reworded, near its finish.

    The finish has been found, so the start lies shortly before it (at most
    FUZZY_WINDOW paragraphs), and after the end of the previous quote (prev) when
    that's in the same chapter: in prev's own paragraph only the text after it is
    searched, since a start before it would restore text that quote already restored.
    See fuzzy_search for when a match is accepted. Returns (start_instance,
    finish_instance, book_text), where book_text is the book's own wording of the
    matched stretch, or None.
    """
    places = []
    for finish in instances_in_chapter(finish_instances, chapter):
        finish_chapter, finish_line = finish
        low = max(0, finish_line - FUZZY_WINDOW)
        if prev is not None and prev[0] == finish_chapter and prev[1] <= finish_line:
            low = max(low, prev[1])
        for line in range(low, finish_line + 1):
            offset = 0
            if prev is not None and (prev[0], prev[1]) == (finish_chapter, line):
                offset = max(0, prev[2] + 1)
            places.append(((finish_chapter, line), finish, offset))

    match = fuzzy_search(args, book_arrays, start_token, places)
    if match is None:
        return None
    start, finish, pieces, joiners, first_word, last_word, _, tail = match
    last_word = extend_over_tail(pieces, last_word, tail, start_token)
    return start, finish, join_pieces(pieces, joiners, first_word, last_word + 1)


def find_fuzzy_finish(args, book_arrays, finish_token, start_token, start_instances, chapter):
    """Find a finish the fic reworded, after its start: find_fuzzy_start's mirror image.

    The start has been found, so the finish lies shortly after it (at most FUZZY_WINDOW
    paragraphs); in the start's own paragraph, only after the start fragment, when that
    can be placed. Both ends of the match are moved over the book's version of any of
    the fic's edge words that didn't match (extend_over_head, extend_over_tail), so
    trimming cuts before the book's wording and prev lands after it. Returns
    (start_instance, finish_instance, book_text), or None.
    """
    places = []
    for start in instances_in_chapter(start_instances, chapter):
        start_chapter, start_line = start
        high = min(len(book_arrays[start_chapter]) - 1, start_line + FUZZY_WINDOW)
        for line in range(start_line, high + 1):
            offset = 0
            if line == start_line and start_token:
                words, _ = split_pieces(book_arrays[start_chapter][line])
                located = locate_fragment(args, words, start_token.split(" "))
                if located is not None:
                    offset = located[1] + 1
            places.append(((start_chapter, line), start, offset))

    match = fuzzy_search(args, book_arrays, finish_token, places)
    if match is None:
        return None
    finish, start, pieces, joiners, first_word, last_word, head, tail = match
    first_word = extend_over_head(pieces, first_word, head, finish_token)
    last_word = extend_over_tail(pieces, last_word, tail, finish_token)
    return start, finish, join_pieces(pieces, joiners, first_word, last_word + 1)


def settle_prev(args, book_arrays, prev, looked_up, effective):
    """Embedded mode: move prev past the rest of a finish that was only found shortened.

    get_instances shortens a fragment it can't find whole, keeping its first words.
    Outside embedded mode that marks where book text gives way to fic narration, so the
    shortened end is the real end. Inside bold the whole fragment is book text, and it
    was only shortened because the fic's wording differs ("I had" for "I'd"), so the
    quote runs on past the shortened part. The fic's remaining words are lined up with
    the book text that follows (fuzzy_score), and prev moves to where they end. When
    they don't line up (scoring under FUZZY_MIN_SCORE, or starting more than
    SETTLE_MAX_SKIP words on), the paragraph's end is the estimate instead. Either way
    the next quote can't start inside text this one already restored, and a next quote
    that starts later in the same paragraph can still be found (see find_fuzzy_start).
    """
    if prev is None or looked_up[-1] == effective[-1]:
        return prev
    chapter, line, pos = prev
    pieces, _ = split_pieces(book_arrays[chapter][line])
    rest = looked_up[-1].split()[len(effective[-1].split()):]
    rest_tokens = clean_fragment(args, " ".join(rest), ["total"]).split()
    after = pieces[pos + 1:]
    if rest_tokens and after:
        score, first, last, _, tail = fuzzy_score(rest_tokens, clean_tokens(args, after))
        if (first is not None and score >= FUZZY_MIN_SCORE
                and token_to_word(args, after, first) <= SETTLE_MAX_SKIP):
            end = pos + 1 + token_to_word(args, after, last)
            return [chapter, line, extend_over_tail(pieces, end, tail, looked_up[-1])]
    return [chapter, line, len(pieces) - 1]


def emit_unchanged(spans, narrations, space_before):
    """Lay a quote unit back out as it was, for quotes we couldn't fill."""
    pieces = [(_bold(spans[0]), space_before)]
    for index, (text, lead_space, trail_space) in enumerate(narrations):
        pieces.append((text, lead_space))
        pieces.append((_bold(spans[index + 1]), trail_space))
    return pieces


def do_embedded_paragraph(args, line, book_arrays, chapter, prev, regex):
    """Process one fic paragraph in embedded mode.

    Returns (paragraphs, prev). paragraphs is None when the line should be left
    exactly as the fic wrote it.
    """
    segments = split_bold_segments(args, line)

    if not any(is_bold for is_bold, _, _ in segments):
        # No bold marking means no quote we can trust. Embedded mode makes no
        # guesses about unmarked text, so the line is left alone.
        do_print(args, f"No Bold: {line}")
        return None, prev

    paragraphs = []
    current = []
    expanded = False

    for kind, payload, narrations, space_before in group_quote_units(segments, regex):
        if kind == "plain":
            current.append((payload, space_before))
            continue

        sentence = build_quote_sentence(payload, regex)

        if not has_ellipsis(sentence, regex):
            # A bold quote with no gap in it: nothing to restore.
            current.extend(emit_unchanged(payload, narrations, space_before))
            continue

        restored, prev = expand_quote(args, book_arrays, chapter, prev, sentence,
                                      payload, narrations, regex)
        if restored is None:
            current.extend(emit_unchanged(payload, narrations, space_before))
            continue

        expanded = True
        current.append((restored[0], space_before))

        # Narration that interrupted this quote follows the restored passage and
        # the fic's own closing punctuation: once the gap is filled there is no
        # longer a point inside the passage where the fic broke off.
        # A quote spanning several book paragraphs breaks the fic's paragraph too;
        # whatever follows it in the fic continues from the last one.
        if len(restored) > 1:
            paragraphs.append(stitch(current))
            paragraphs.extend(restored[1:-1])
            current = [(restored[-1], False)]

    if current:
        paragraphs.append(stitch(current))

    if not expanded:
        return None, prev

    return [paragraph for paragraph in paragraphs if paragraph], prev


def determine_chapter_embedded(args, line, book_arrays, chapters, prev, regex):
    """Vote on the book chapter using only the bold-marked quotes in one paragraph."""
    segments = split_bold_segments(args, line)
    if not any(is_bold for is_bold, _, _ in segments):
        return chapters, prev

    for kind, payload, _, _ in group_quote_units(segments, regex):
        if kind != "quote":
            continue

        sentence = build_quote_sentence(payload, regex)
        if not has_ellipsis(sentence, regex) or find_book_ellipsis(args, sentence, book_arrays) is not None:
            continue

        do_print(args, "")
        do_print(args, "---")
        tokens = get_fragments(args, sentence, regex)
        looked_up = tokens
        instances, tokens, *_ = get_instances(args, tokens, book_arrays, get_biggest_key(chapters))
        effective = tokens
        tokens, instances = drop_ambiguous_words(tokens, instances, get_biggest_key(chapters))
        if no_instances(instances[0]) and no_instances(instances[-1]):
            do_print(args, f"Not Found: {sentence}")
            continue

        middle_parts, given_chapter, new_prev, _ = assemble_line(
            args, book_arrays, instances, get_biggest_key(chapters), tokens, sentence, prev)
        if middle_parts is None:
            continue

        if given_chapter != -1:
            chapters = add_to_key(chapters, given_chapter)
        prev = settle_prev(args, book_arrays, new_prev, looked_up, effective)

    return chapters, prev


def do_ellipses(args, item, book_arrays, soup):
    # Given chapter soup and the book_arrays arrays, find all ellipses lines and switch to full quotes.
    text = item.get_content().decode('utf-8')
    
    lines = parse_xhtml(text)
    final = []

    chapter = determine_chapter(args, lines, book_arrays)

    prev = None

    for line in lines:
        m0 = re.search(r"[<]p\b", line)
        if m0 == None:
            final.append(line)
            continue


        # Check if this line contains an ellipsis.
        regex = ELLIPSIS_REGEX
        m1 = re.search(regex, line)
        if m1 == None:
            final.append(line)
            continue

        if chapter == -1:
            final.append(line)
            continue

        tags = get_tags(line)

        if args.embedded:
            assembled, prev = do_embedded_paragraph(args, line, book_arrays, chapter, prev, regex)
            if assembled is None:
                final.append(line)
                continue
            do_print(args, f"FINAL: {assembled}")
            for p_line in assembled:
                final.append(tags[0] + p_line + tags[1])
            continue

        sentence = clean_fragment(args, line, ["punc", "tags"])

        if find_book_ellipsis(args, sentence, book_arrays) is not None:
            # Its ellipses are the book's own, so nothing was cut: it stays as written.
            do_print(args, f"Book Ellipsis: {sentence}")
            final.append(line)
            continue

        # Split sentence on ellipsis to get the verbatim fic text framing the gap.
        fic_pre, fic_post = fic_edges(sentence, regex)

        do_print(args, "")
        do_print(args, "")
        do_print(args, "===")
        do_print(args, f"Current Chapter: {chapter}")
        tokens = get_fragments(args, sentence, regex)
        do_print(args, f"Tokens: {tokens}")
        looked_up = tokens
        instances, tokens, start_embedded, end_embedded = get_instances(args, tokens, book_arrays, chapter)
        do_print(args, f"Instances: {instances}")
        if no_instances(instances[0]) and no_instances(instances[-1]):
            do_print(args, f"Not Found: {sentence}")
            final.append(line)
            continue

        # A start with words that wasn't found may be reworded book text, so it's
        # looked for fuzzily near the finish (see apply_fuzzy_start). Unlike embedded
        # mode, there's no bold to say it's book text rather than fic narration, so if
        # that fails, assemble_line still guesses from the finish or prev.
        tokens, instances, _ = apply_fuzzy_start(args, book_arrays, tokens, instances, chapter, prev, looked_up)
        tokens, instances = apply_fuzzy_finish(args, book_arrays, tokens, instances, chapter, looked_up)

        # Detect fic narration between book quotes: a middle token that has text
        # but no matching book instances.  In that case the two book-quote sides
        # are assembled independently and the narration is preserved between them.
        mid_fic_idxs = [i for i in range(1, len(tokens) - 1)
                        if tokens[i] and not instances[i]]

        if mid_fic_idxs:
            assembled = _assemble_split(
                args, book_arrays, instances, chapter, tokens,
                fic_pre, fic_post, mid_fic_idxs, line, prev,
                start_embedded, end_embedded)
            if assembled is None:
                final.append(line)
                continue
            # prev tracking is skipped for split lines (two independent anchors).
        else:
            middle_parts, _, new_prev, edge_words = assemble_line(args, book_arrays, instances, chapter, tokens, line, prev)
            if middle_parts is None:
                final.append(line)
                continue
            prev = new_prev
            start_end_word, end_start_word, finish_found = edge_words if edge_words is not None else (None, None, False)

            rest_of_first, intervening, prefix_of_end = middle_parts

            fic_pre = fix_edge_word(args, fic_pre, start_end_word, -1)
            fic_post = fix_edge_word(args, fic_post, end_start_word, 0)

            if not start_embedded and not end_embedded:
                # Normal case: fic_pre and fic_post are book fragments, so the entire
                # assembled line is book text — bold it all.
                # Exception: when the finish position wasn't found, the book expansion
                # already covers the rest of the paragraph so fic_post must not be merged
                # (it would duplicate that text). Keep it as plain text instead.
                if not intervening:
                    if finish_found:
                        full = " ".join(p for p in [fic_pre, rest_of_first, prefix_of_end, fic_post] if p)
                        assembled = [f"<b>{full}</b>" if full else ""]
                    else:
                        book_full = " ".join(p for p in [fic_pre, rest_of_first, prefix_of_end] if p)
                        assembled = [" ".join(p for p in [f"<b>{book_full}</b>" if book_full else "", fic_post] if p)]
                else:
                    first_line = " ".join(p for p in [fic_pre, rest_of_first] if p)
                    if finish_found:
                        last_line = " ".join(p for p in [prefix_of_end, fic_post] if p)
                        assembled = ([f"<b>{first_line}</b>"] + [f"<b>{l}</b>" for l in intervening]
                                     + [f"<b>{last_line}</b>"])
                    else:
                        last_book = prefix_of_end or ""
                        assembled = ([f"<b>{first_line}</b>"] + [f"<b>{l}</b>" for l in intervening]
                                     + [" ".join(p for p in [f"<b>{last_book}</b>" if last_book else "", fic_post] if p)])
            else:
                # Embedded case: fic_pre or fic_post contains non-book narrative text —
                # bold only the recovered book content, not the fic framing.
                if not intervening:
                    book_part = " ".join(p for p in [rest_of_first, prefix_of_end] if p)
                    parts = []
                    if not start_embedded:
                        # fic_pre is book text — merge with book_part into one bold block.
                        combined_start = " ".join(p for p in [fic_pre, book_part] if p)
                        if combined_start:
                            parts.append(f"<b>{combined_start}</b>")
                    else:
                        if fic_pre:
                            parts.append(fic_pre)
                        if book_part:
                            parts.append(f"<b>{book_part}</b>")
                    if fic_post:
                        parts.append(f"<b>{fic_post}</b>" if not end_embedded else fic_post)
                    assembled = [" ".join(parts)]
                else:
                    if not start_embedded:
                        # fic_pre is book text — merge with rest_of_first into one bold block.
                        first_combined = " ".join(p for p in [fic_pre, rest_of_first] if p)
                        first_line = f"<b>{first_combined}</b>" if first_combined else ""
                    else:
                        first_book = f"<b>{rest_of_first}</b>" if rest_of_first else ""
                        first_line = " ".join(p for p in [fic_pre, first_book] if p)
                    middle_lines = [f"<b>{l}</b>" for l in intervening]
                    last_book = f"<b>{prefix_of_end}</b>" if prefix_of_end else ""
                    last_post = f"<b>{fic_post}</b>" if (fic_post and not end_embedded) else fic_post
                    last_line = " ".join(p for p in [last_book, last_post] if p)
                    assembled = [first_line] + middle_lines + [last_line]

        do_print(args, f"FINAL: {assembled}")
        for p_line in assembled:
            full_line = tags[0] + p_line + tags[1]
            final.append(full_line)

    new_chapter = list_to_string(final).encode('utf-8')

    return new_chapter


def determine_chapter(args, lines, book_arrays):
    # Using given quotes, determine the most likely chapter and return it.

    chapters = {}
    prev = None

    for line in lines:
        # Exit early once one chapter is solidly in the lead.
        current_best = get_biggest_key(chapters)
        if current_best != -1 and chapters[current_best] >= 10:
            break

        m0 = re.search(r"[<]p\b", line)
        if m0 == None:
            continue

        # Check if this line contains an ellipsis.
        regex = ELLIPSIS_REGEX
        m1 = re.search(regex, line)
        if m1 == None:
            continue

        if args.embedded:
            chapters, prev = determine_chapter_embedded(args, line, book_arrays, chapters, prev, regex)
            continue

        sentence = clean_fragment(args, line, ["punc", "tags"])
        if find_book_ellipsis(args, sentence, book_arrays) is not None:
            continue

        do_print(args, "")
        do_print(args, "")
        do_print(args, "---")
        tokens = get_fragments(args, sentence, regex)

        instances, tokens, *_ = get_instances(args, tokens, book_arrays, get_biggest_key(chapters))
        if no_instances(instances[0]) and no_instances(instances[-1]):
            do_print(args, f"Not Found: {sentence}")
            continue

        middle_parts, given_chapter, new_prev, _ = assemble_line(args, book_arrays, instances, get_biggest_key(chapters), tokens, sentence, prev)
        if middle_parts is None:
            continue
        if given_chapter != -1:
            chapters = add_to_key(chapters, given_chapter)
        prev = new_prev

    return get_biggest_key(chapters)



def get_fragments(args, sentence, regex):
    """Do basic line cleaning, split into fragments by regex."""
    
    raw_tokens = re.split(regex, sentence)
    tokens = []
    last = len(raw_tokens) - 1
    for index, token in enumerate(raw_tokens):
        if token == "":
            tokens.append("")
            continue
        elif token == None:
            continue
        elif not contains_alnum(token):
            # The regex's capture groups put the ellipses themselves in raw_tokens,
            # so punctuation is normally skipped. But the first and last pieces are
            # the quote's outer edges, and there a bare mark (e.g. the closing '"' in
            # 'Dirty rotten ..."') means the same as nothing at all: the quote runs on
            # past the ellipsis. Skipping it would promote the neighbouring fragment
            # to the edge and cut the restored text short.
            if index == 0 or index == last:
                tokens.append("")
            continue

        # If there's only one word in the token, read it as empty.
        # There's not enough to go on.
        # In embedded mode it's searched for anyway, and kept only if it turns out to
        # be unique (see drop_ambiguous_words).
        # Only words with letters or digits count: 'But - "' is one word.
        if word_count(token) < 2 and not args.embedded:
            tokens.append("")
            continue

        tokens.append(clean_fragment(args, token, ["punc"]))

    return tokens



def instances_in_chapter(instances, chapter):
    """Instances within chapter, or all of them when no chapter is known yet (-1)."""
    return [instance for instance in instances if chapter == -1 or instance[0] == chapter]


def drop_ambiguous_words(tokens, instances, chapter):
    """Embedded mode: blank one-word fragments that don't occur exactly once.

    get_fragments keeps one-word pieces in embedded mode, since the bold already
    says they're book text. But a single word is usually common, and a common one
    would anchor the quote in the wrong place, so it's only used when it's unique
    in the chapter. Otherwise it goes back to "", as it would outside embedded mode.
    """
    tokens, instances = list(tokens), list(instances)
    for index, token in enumerate(tokens):
        if not token or word_count(token) != 1:
            continue
        found = instances_in_chapter(instances[index], chapter)
        if len(found) == 1:
            instances[index] = found
        else:
            tokens[index], instances[index] = "", []
    return tokens, instances


def fic_edges(sentence, regex):
    """The fic's own text before the first gap and after the last: (fic_pre, fic_post).

    A piece holding only punctuation is an open edge (see get_fragments): the restored
    book text runs to the end of its paragraph and carries its own punctuation, so the
    fic's mark is dropped rather than tacked on after it as a duplicate.
    """
    parts = re.split(regex, sentence)
    fic_pre = parts[0].strip() if parts else ""
    fic_post = parts[-1].strip() if len(parts) > 1 else ""
    if not contains_alnum(fic_pre):
        fic_pre = ""
    if not contains_alnum(fic_post):
        fic_post = ""
    return fic_pre, fic_post


def word_count(text):
    """Number of words in text that hold a letter or digit."""
    return sum(1 for word in text.split() if contains_alnum(word))


def contains_alnum(token):
    """Check if string contains alphanumeric characters."""
    for character in token:
        if character.isalnum():
            return True
    return False

def add_to_key(chapters, key):
    if chapters.get(key) == None:
        chapters[key] = 1
    else:
        chapters[key] += 1

    return chapters

def get_biggest_key(chapters):
    if chapters == {}:
        return -1
    else:
        biggest = max(chapters, key=chapters.get)
        if chapters[biggest] >= 5:
            return biggest
        else:
            return -1

def assemble_line(args, arrays, instances, chapter_index, tokens, initial_line, prev):
    final_lines = []

    start_index, finish_index = open_edge_anchors(tokens, instances)
    start_instances = instances[start_index]
    finish_instances = instances[finish_index]
    middle_instances = instances[start_index + 1:finish_index]

    start_pos, finish_pos = choose_instances(start_instances, finish_instances, middle_instances, chapter_index, prev)
    if start_pos == None and finish_pos == None:
        do_print(args, f"Not Quality: {initial_line}")
        do_print(args, "")
        return None, -1, None, None
    else:
        do_print(args, "---")

    if start_pos == None:
        chapter = finish_pos[0]
        start = finish_pos[1]
        finish = finish_pos[1]
    elif finish_pos == None: 
        chapter = start_pos[0]
        start = start_pos[1]
        finish = start_pos[1]
    else:
        chapter = start_pos[0]
        start = start_pos[1]
        finish = finish_pos[1]

    do_prev = False

    # Add context in cases where only finish_instances is given and the position of the quote isn't right at the start of the chapter.
    if start_pos == None and start >= 2:
        # prev = [chapter, line, word]
        finish_line_words, _ = split_pieces(arrays[chapter][finish])
        _, finish_trim_idx = get_trim_parameters(args, finish_line_words, tokens[-1].split())
        if finish_trim_idx + 1 > 30:
            do_print(args, "Reason: End line is long enough to stand alone.")
        elif prev == None:
            start = start - 2
            do_print(args, "Reason: Prev is none.")
        elif chapter != prev[0]:
            start = start - 2
            do_print(args, "Reason: Prev is from different chapter.")
        elif finish < prev[1] or finish - prev[1] > 3:
            start = start - 2
            do_print(args, "Reason: Prev too far.")
        else:
            start = prev[1]
            do_prev = True


    do_print(args, f"Prev: {prev}")

    if start == finish:
        final_lines = [arrays[chapter][start]]
    else: 
        # A long span is only trusted when both ends were matched on fragments long
        # enough to be distinctive. Otherwise a short, common fragment may have matched
        # the wrong place, and the quote is left as the fic wrote it rather than
        # restored from a guessed position.
        anchors = (tokens[start_index], tokens[finish_index])
        if finish - start > MAX_UNCONFIRMED_SPAN and not is_confident_span(
                args, anchors, (start_instances, finish_instances), start_pos, finish_pos):
            do_print(args, f"Not Quality: span of {finish - start} lines without confident ends: {initial_line}")
            do_print(args, "")
            return None, -1, None, None

        for line in arrays[chapter][start:finish + 1]:
            final_lines.append(line)

    do_print(args, f"TOKENS: {tokens}")
    do_print(args, f"PRE-TRIM: {final_lines}")
    if final_lines == []:
        do_print(args, "Aborted: empty token(s).")
        return None, -1, None, None
    rest_of_first, intervening, prefix_of_end, prev_pos, edge_words = trim_lines(args, final_lines, tokens, [start_pos, finish_pos], prev, do_prev)
    do_print(args, f"POST-TRIM: {(rest_of_first, intervening, prefix_of_end)}")
    do_print(args, "")
    prev = [chapter, finish, prev_pos]

    return (rest_of_first, intervening, prefix_of_end), chapter, prev, edge_words

def open_edge_anchors(tokens, instances):
    """Indexes of the fragments that locate the start and finish of the quote.

    Normally the outer fragments. But an outer fragment of "" is an open edge (the
    quote runs on past the ellipsis) and has no position of its own, so the nearest
    fragment inward that was found in the book anchors that side instead; trim_lines
    still sees the "" edge token and takes that paragraph from its beginning or to
    its end. Without this, a quote like 'a b c ... d e ...' would be restored from
    its start position alone, dropping every paragraph up to 'd e'.
    """
    start_index, finish_index = 0, len(tokens) - 1
    if tokens[start_index] == "" and not instances[start_index]:
        for index in range(1, finish_index):
            if instances[index]:
                start_index = index
                break
    if tokens[finish_index] == "" and not instances[finish_index]:
        for index in range(finish_index - 1, start_index, -1):
            if instances[index]:
                finish_index = index
                break
    return start_index, finish_index

def is_confident_span(args, anchor_tokens, anchor_instances, start_pos, finish_pos):
    """True when both ends of a quote can be trusted to anchor a long span.

    By default an end is trusted when its fragment has at least MIN_CONFIDENT_WORDS
    words, the length get_instances already treats as distinctive; length there also
    guards the boundary between fic and book text. In embedded mode the bold settles
    that boundary, so a shorter fragment is also trusted when it pins down one place,
    i.e. occurs exactly once in the chapter. Length still counts there too: a long
    fragment that repeats is usually resolved correctly by choose_instances' ordering.
    """
    if start_pos is None or finish_pos is None:
        return False
    chapter = start_pos[0]
    for token, instances in zip(anchor_tokens, anchor_instances):
        long_enough = len(token.split()) >= MIN_CONFIDENT_WORDS
        unique = args.embedded and len(instances_in_chapter(instances, chapter)) == 1
        if not (long_enough or unique):
            return False
    return True

def trim_lines(args, final_lines, tokens, positions, prev, use_prev):
    """Returns (rest_of_first, intervening, prefix_of_end, prev_pos, edge_words).

    rest_of_first:  book text after the start fragment on the first line.
    intervening:    middle book lines unchanged.
    prefix_of_end:  book text before the end fragment on the last line.
    prev_pos:       piece index (see split_pieces) of end of end fragment in the last line,
                    for prev tracking.
    edge_words:     (start_end_word, end_start_word) — the book's versions (see
                    edge_candidates) of the last word of the start fragment and first word
                    of the end fragment, or None when no genuine match was found for that side.
    """
    do_print(args, f"Start Pos: {positions[0]}.")
    do_print(args, f"Finish Pos: {positions[1]}.")
    length = len(final_lines)

    start_fragment = tokens[0]
    finish_fragment = tokens[-1]
    frag_start_words = start_fragment.split(" ")
    frag_finish_words = finish_fragment.split(" ")

    # Book lines are handled as pieces (see split_pieces), so cuts can fall inside
    # dash- and hyphen-joined words; the "words" names below are pieces.
    complete_start_words, start_joiners = split_pieces(final_lines[0])

    start_end_word = None  # book's last word of start fragment, when a real match is found
    end_start_word = None  # book's first word of end fragment, when a real match is found

    # Determine from_pos: first word of middle (= one past end of start fragment).
    if use_prev:
        if len(complete_start_words) > prev[2] + 2:
            from_pos = prev[2] + 1
        elif len(final_lines) > 1:
            final_lines.pop(0)
            length = len(final_lines)
            complete_start_words, start_joiners = split_pieces(final_lines[0])
            from_pos = 0
        else:
            from_pos = 0
    elif positions[0] is None or not start_fragment:
        # No start fragment to trim after: either it wasn't found, or it's an open
        # edge anchored on a later fragment, so the paragraph is taken from the start.
        from_pos = 0
    else:
        if locate_fragment(args, complete_start_words, frag_start_words) is None:
            report_trim_miss(args, "start", start_fragment, final_lines[0])
        start_of_start, end_of_start = get_trim_parameters(args, complete_start_words, frag_start_words)
        attached = attached_end(args, complete_start_words, start_joiners, end_of_start)
        from_pos = attached + 1
        # Only trust the book word when locate_fragment found a genuine match (not a fallback).
        if end_of_start < len(complete_start_words) - 1 or start_of_start != 0 or from_pos <= len(complete_start_words):
            start_end_word = (edge_candidates(complete_start_words, start_joiners, end_of_start, attached)
                              if end_of_start < len(complete_start_words) else None)

    # Determine where end fragment starts in last line, and prev_pos.
    complete_finish_words, finish_joiners = split_pieces(final_lines[length - 1])
    # On a single line the finish comes after the start, so only search past it.
    search_from = from_pos if length == 1 else 0
    finish_search_words = complete_finish_words[search_from:]
    if finish_fragment:
        start_of_end = get_end_start_pos(args, finish_search_words, frag_finish_words)
        if start_of_end == len(finish_search_words):
            start_of_end = None  # not found
            if positions[1] is not None:
                report_trim_miss(args, "finish", finish_fragment, final_lines[length - 1])
        else:
            start_of_end += search_from
        if start_of_end is not None and positions[1] is not None:
            # Genuine finish match: record the book's first word of the end fragment.
            end_start_word = (edge_candidates(complete_finish_words, finish_joiners, start_of_end, start_of_end)
                              if start_of_end < len(complete_finish_words) else None)
    else:
        start_of_end = None

    if positions[1] is None:
        final_finishing_pos = len(complete_finish_words) - 1
    else:
        _, final_finishing_pos = get_trim_parameters(args, finish_search_words, frag_finish_words)
        final_finishing_pos += search_from

    finish_found = positions[1] is not None
    edge_words = (start_end_word, end_start_word, finish_found)

    if length == 1:
        # Single book line: middle text sits between end of start fragment and start of end fragment.
        if start_of_end is not None:
            to_pos = start_of_end
        else:
            to_pos = len(complete_start_words)
        rest_of_first = join_pieces(complete_start_words, start_joiners, from_pos, to_pos)
        # As in text_before: a dash joining the middle to the end fragment is book text.
        if (rest_of_first and to_pos < len(start_joiners) and not is_space(start_joiners[to_pos])
                and not starts_with_dash(finish_fragment)):
            rest_of_first += start_joiners[to_pos].rstrip()
        prev_pos = final_finishing_pos
        return rest_of_first, [], "", prev_pos, edge_words
    else:
        rest_of_first = join_pieces(complete_start_words, start_joiners, from_pos)
        # Blank spacer paragraphs (the book sets letters and signs off with them) are
        # dropped, so they don't come out as empty bold paragraphs.
        intervening = [line for line in final_lines[1:length - 1] if line.strip()]
        if start_of_end is not None:
            prefix_of_end = text_before(complete_finish_words, finish_joiners, start_of_end,
                                        keep_dash=not starts_with_dash(finish_fragment))
        else:
            prefix_of_end = join_pieces(complete_finish_words, finish_joiners)
        prev_pos = final_finishing_pos
        return rest_of_first, intervening, prefix_of_end, prev_pos, edge_words

# What separates the pieces of a book line: whitespace (including non-breaking
# spaces) or a run of hyphens/dashes, with any whitespace around it. These are the
# places clean_fragment turns into spaces, so pieces line up with cleaned tokens.
JOINER_REGEX = re.compile(r"(\s*[-\u2010\u2011\u2013\u2014]+\s*|\s+)")

def split_pieces(line):
    """Split a book line into (pieces, joiners) for trimming.

    joiners[i] is the text between pieces[i - 1] and pieces[i] (joiners[0] is "").
    Splitting at dashes and hyphens as well as spaces lets a cut fall inside
    "too—Mr." or "electric-blue", and join_pieces puts back exactly what the book had.
    """
    parts = JOINER_REGEX.split(line)
    return parts[0::2], [""] + parts[1::2]

def join_pieces(pieces, joiners, start=0, end=None):
    """Book text of pieces[start:end] with their joiners. The joiner before
    pieces[start] is left off: at a cut, the fic's own text stands on that side."""
    end = len(pieces) if end is None else end
    if start >= end:
        return ""
    return pieces[start] + "".join(joiners[i] + pieces[i] for i in range(start + 1, end))

def is_space(joiner):
    return joiner == "" or joiner.isspace()

def attached_end(args, pieces, joiners, index):
    """Extend index over punctuation-only pieces fastened to it by a dash, like the
    "—”" of "didn’t—”", so a cut after a word keeps its trailing punctuation."""
    while (index + 1 < len(pieces) and not is_space(joiners[index + 1])
           and not clean_fragment(args, pieces[index + 1], ["total"])):
        index += 1
    return index

def text_before(pieces, joiners, index, keep_dash=True):
    """Book text before pieces[index]. A dash joining it to the cut is book text the
    fic's fragment usually doesn't carry ("too—" before "Mr."), so it's kept, unless
    keep_dash is False because the fragment brings its own (see starts_with_dash)."""
    text = join_pieces(pieces, joiners, 0, index)
    if keep_dash and index < len(joiners) and not is_space(joiners[index]):
        text += joiners[index].rstrip()
    return text

def starts_with_dash(fragment):
    """True when the fic's fragment opens with its own dash, like "- it sounds"."""
    return re.match(r"\s*[-\u2010\u2011\u2013\u2014]", fragment) is not None

def edge_candidates(pieces, joiners, first, last):
    """The book's versions of an edge word for fix_edge_word: the whole space-delimited
    word around pieces[first:last + 1] (e.g. "“Iris-messaging,”"), then just those
    pieces (e.g. "Blood.”" when the fic split "Half-Blood" into two words)."""
    start, end = first, last
    while start > 0 and not is_space(joiners[start]):
        start -= 1
    while end + 1 < len(pieces) and not is_space(joiners[end + 1]):
        end += 1
    return (join_pieces(pieces, joiners, start, end + 1), join_pieces(pieces, joiners, first, last + 1))

def clean_tokens(args, words):
    """Total-mode tokens of words, cleaned as one string.

    Cleaning can add or remove spaces ("electric-blue" → "electric blue",
    "sword—Mr." → "sword mr", a bare "“" → nothing), so a word's token count
    isn't always one. Comparing tokens rather than words keeps the fic and the
    book in step regardless.
    """
    return clean_fragment(args, " ".join(words), ["total"]).split()

def token_to_word(args, complete_words, token_index):
    """Index of the word in complete_words that holds token token_index of
    clean_tokens(complete_words), or len(complete_words) if there's no such token."""
    token_count = 0
    for k, word in enumerate(complete_words):
        token_count += len(clean_fragment(args, word, ["total"]).split())
        if token_count > token_index:
            return k
    return len(complete_words)

def find_token_sequence(line_tokens, frag_tokens):
    """Token index where frag_tokens first occurs in line_tokens, or None.

    The last fragment token is matched as a prefix to handle truncated possessives
    (e.g. fic "Kronos'" cleans to "kronos"; book "Kronos's" cleans to "kronoss") and
    cut-off words ("toward" vs "towards", "was" vs "wasn't", "think" vs "thinking").
    """
    last = len(frag_tokens) - 1
    for i in range(len(line_tokens) - last):
        if all(line_tokens[i + j] == frag_tokens[j] for j in range(last)) \
                and line_tokens[i + last].startswith(frag_tokens[last]):
            return i
    return None

def locate_fragment(args, complete_words, fragment_words):
    """(first_word, last_word) indexes of fragment_words within complete_words, or None.

    Matching is done on cleaned tokens (see clean_tokens), so a hyphenated or
    dash-joined book word lines up with the fic's two words, and words that clean
    to nothing, like a bare quote mark, are skipped on both sides. Failing that, it
    tries again ignoring spaces (see find_spaceless), for words the fic joined. A match that
    starts or ends partway through a book word covers that whole word.
    """
    frag_tokens = clean_tokens(args, fragment_words)
    if not frag_tokens:
        return None
    line_tokens = clean_tokens(args, complete_words)
    match = find_token_sequence(line_tokens, frag_tokens)
    if match is not None:
        first, last = match, match + len(frag_tokens) - 1
    else:
        # Second attempt ignoring where the spaces fall, as lookup_fragments does.
        spaceless = find_spaceless(line_tokens, frag_tokens)
        if spaceless is None:
            return None
        first, last = spaceless
    return token_to_word(args, complete_words, first), token_to_word(args, complete_words, last)

def report_trim_miss(args, side, fragment, line):
    """Verbose notice that trim_lines couldn't place a fragment in the paragraph its
    lookup found it in, so get_trim_parameters' fallback decides the cut instead.
    That shouldn't happen; when it does, it's usually a wrong instance choice."""
    do_print(args, f"Trim Not Found: {side} {fragment!r} in {line!r}")

def get_trim_parameters(args, complete_words, fragment_words):
    """(first_word, last_word) of fragment_words in complete_words (see locate_fragment).

    When it isn't found, the end falls back to the last word, and the start to the
    first word holding the fragment's first token (or 0 when there's none).
    """
    located = locate_fragment(args, complete_words, fragment_words)
    if located is not None:
        return located

    frag_tokens = clean_tokens(args, fragment_words)
    line_tokens = clean_tokens(args, complete_words)
    if frag_tokens and frag_tokens[0] in line_tokens:
        return token_to_word(args, complete_words, line_tokens.index(frag_tokens[0])), len(complete_words) - 1
    return 0, len(complete_words) - 1

def get_end_start_pos(args, complete_words, fragment_words):
    """Index of the word in complete_words where fragment_words starts (see
    locate_fragment), or len(complete_words) if not found."""
    located = locate_fragment(args, complete_words, fragment_words)
    return len(complete_words) if located is None else located[0]


def filter_by_middle(start_instances, finish_instances, middle_instances):
    """Filter (start, finish) pairs to those with at least one middle instance between them.
    Falls back to unfiltered if no pairs survive."""
    active_middles = [m for m in middle_instances if m]
    if not active_middles:
        return start_instances, finish_instances

    good_starts = set()
    good_finishes = set()

    for start in start_instances:
        for finish in finish_instances:
            if start[0] != finish[0]:
                continue
            chapter = start[0]
            start_line = start[1]
            finish_line = finish[1]
            valid = True
            for mid_list in active_middles:
                chapter_mids = [m for m in mid_list if m[0] == chapter]
                if not chapter_mids:
                    continue
                if not any(start_line <= m[1] <= finish_line for m in chapter_mids):
                    valid = False
                    break
            if valid:
                good_starts.add(start)
                good_finishes.add(finish)

    if not good_starts:
        return start_instances, finish_instances

    return sorted(good_starts), sorted(good_finishes)


def choose_instances(start_instances, finish_instances, middle_instances, chapter_index, prev):
    # Check if the instances are in the correct chapter.
    start_instances = find_chapter_indexes(start_instances, chapter_index)
    finish_instances = find_chapter_indexes(finish_instances, chapter_index)

    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    elif no_instances(start_instances):
        start_instances, finish_instances = choose_by_prev(start_instances, finish_instances, chapter_index, prev)
    elif no_instances(finish_instances):
        pass
    else:
        # Narrow down options: must have a start and end fragment in the same chapter.
        start_instances, finish_instances = find_common_chapters(start_instances, finish_instances)

        # Use middle fragments to filter ambiguous (start, finish) pairs.
        start_instances, finish_instances = filter_by_middle(start_instances, finish_instances, middle_instances)

        # Narrow our options by choosing start and finish instances by proximity.
        start_instances, finish_instances = choose_by_proximity(start_instances, finish_instances)

        start_instances, finish_instances = choose_by_prev(start_instances, finish_instances, chapter_index, prev)

    # Now choose first index of what's left.
    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    elif no_instances(start_instances):
        # Just consider finish instances for the entire thing.
        start_pos = None
        finish_pos = finish_instances[0]
    elif no_instances(finish_instances):
        start_pos = start_instances[0]
        finish_pos = None
    else:
        start_pos = start_instances[0]
        finish_pos = finish_instances[0]

    return start_pos, finish_pos

def choose_by_prev(start_instances, finish_instances, chapter_index, prev):
    # Check prev validity.
    if prev == None or chapter_index != prev[0]:
        return start_instances, finish_instances
    
    # So prev and start/finish instances are all in the same chapter, so we can disregard that.
    if len(start_instances) > 0:
        chapter_number = start_instances[0][0]
    else:
        chapter_number = finish_instances[0][0]

    start_options = get_line_numbers(start_instances)
    finish_options = get_line_numbers(finish_instances)

    if len(start_options) > 0:
        # Choose the closest start_instance to prev.
        start_index = find_closest_number(prev[1], start_options)
        if start_index == None:
            return start_instances, finish_instances
        
        start_instances = rebuild_instances(chapter_number, [start_index])

        # If there is a start instance, choose the closest finish_instance to start.
        finish_index = find_closest_number(start_index, finish_options)
        if finish_index == None:
            return start_instances, finish_instances
        else:
            finish_instances = rebuild_instances(chapter_number, [finish_index])
            return start_instances, finish_instances
    else:
        # If not, choose the closest finish_instance to prev.
        finish_index = find_closest_number(prev[1], finish_options)
        if finish_index == None:
            return start_instances, finish_instances
        else:
            finish_instances = rebuild_instances(chapter_number, [finish_index])
            return start_instances, finish_instances




def find_closest_number(target, options):
    """Find the closest number from the list options that is higher than target."""
    closest = None
    closest_diff = None

    for number in options:
        if number < target:
            continue
        else:
            # Number is greater than or equal to target.
            diff = number - target
            # We want the option with the smallest possible difference.
            if closest == None or diff < closest_diff:
                closest = number
                closest_diff = diff

    return closest

# TODO Change this to consider all potential end options and somehow choose best one?
# Right now, only considering first available finishing option.
def choose_by_proximity(start_instances, finish_instances):
    if (no_instances(start_instances) or no_instances(finish_instances)):
        return start_instances, finish_instances

    chapter_number = start_instances[0][0]

    start_options = get_line_numbers(start_instances)
    finish_options = get_line_numbers(finish_instances)

    # The first finish with a start at or before it: a finish that no start precedes
    # can't end this quote, and pairing with it would invent a start at its line.
    target = next((finish for finish in finish_options
                   if any(start <= finish for start in start_options)), finish_options[0])
    closest = None
    closest_diff = None

    for number in start_options:
        if number > target:
            continue
        else:
            # Number is less than or equal to target.
            diff = target - number
            # We want the option with the smallest possible difference.
            if closest == None or diff < closest_diff:
                closest = number
                closest_diff = diff

    if closest == None:
        closest = target

    start_instances = rebuild_instances(chapter_number, [closest])
    finish_instances = rebuild_instances(chapter_number, [target])
        
    return start_instances, finish_instances



def rebuild_instances(chapter, options):
    instances = []
    for option in options:
        instances.append((chapter, option))
    
    return instances

def get_line_numbers(instances):
    options = []
    for instance in instances:
        options.append(instance[1])
    
    return options


def no_instances(instances):
    if instances == None or instances == []:
        return True
    return False

def find_chapter_indexes(instances, chapter_index):
    if chapter_index == -1:
        # We don't yet have a valid chapter index found for this chapter.
        return instances

    good = []

    for instance in instances:
        if instance[0] == chapter_index:
            good.append(instance)

    return good


def find_common_chapters(start_instances, finish_instances):
    good_starts = []
    good_finishes = []

    # Iterate over start_instances
    for start in start_instances:
        # Iterate over finish instances
        for finish in finish_instances:
            if start[0] == finish[0]:
                # These two share a chapter.
                good_starts.append(start)
                good_finishes.append(finish)
    
    return sorted(set(good_starts)), sorted(set(good_finishes))

def get_instances(args, tokens, book_arrays, preferred_chapter=None):
    instances = []
    effective_tokens = list(tokens)
    start_embedded = False
    end_embedded = False
    for i, token in enumerate(tokens):
        if token != "":
            insts = lookup_fragments(args, token, book_arrays, preferred_chapter)
            if not insts and (i == 0 or i == len(tokens) - 1):
                # Embedded case: non-book text on the outer edge of the fragment.
                # Grow sub-fragments outward from the ellipsis end; first failure marks
                # the boundary, so use the last successful match.
                # Start: take last-N words. End: take first-N words.
                # Update effective_tokens for both so trim finds the correct book position.
                is_start = (i == 0)
                words = token.split()
                last_insts, last_sub = [], None
                for n in range(2, len(words)):
                    sub = " ".join(words[-n:] if is_start else words[:n])
                    candidate = lookup_fragments(args, sub, book_arrays, preferred_chapter)
                    if candidate:
                        last_insts, last_sub = candidate, sub
                    else:
                        break
                # Only accept the sub-fragment if it is long enough to be distinctive.
                # A 1-2 word sub-fragment is too ambiguous to reliably indicate a real
                # embedded boundary, and accepting it incorrectly suppresses bold on fic_post.
                if last_insts and last_sub and len(last_sub.split()) >= 3:
                    insts = last_insts
                    effective_tokens[i] = last_sub
                    if is_start:
                        start_embedded = True
                    else:
                        end_embedded = True
            instances.append(insts)
        else:
            instances.append([])
    return instances, effective_tokens, start_embedded, end_embedded

def list_to_string(lines):
    string = ""

    for line in lines:
        string = string + line

    return string

# From a line, get the start and end tags.
def get_tags(line):
    tags = re.findall("[<][^<>]+[>]", line, re.DOTALL)
  
    found = False
    index = 0
    while not found:
        if index >= len(tags):
            raise ValueError(f"get_tags received a non-paragraph line: {line}")
        action = get_tag_action(tags[index])
        if action == "p":
            found = True
        else:
            index += 1

    start_tags = tags[0:index + 1]
    end_tags = tags[len(tags) - 1 - index:len(tags)]

    start = "".join(start_tags)
    end = "".join(end_tags)

    return start, end



if __name__ == "__main__":
    main()
