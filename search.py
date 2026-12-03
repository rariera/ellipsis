#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

title = "testdata/tlt.epub"


class BookArrays:
    """Book text arrays with pre-cleaned versions for fast lookup.

    Behaves like a plain list[list[str]] via __getitem__/__iter__/__len__
    so existing code that does arrays[chapter][line] keeps working unchanged.
    lookup_fragments uses .total and .tags to skip per-call cleaning.
    """
    def __init__(self, raw, total, tags):
        self.raw = raw      # list[list[str]] original paragraph text
        self.total = total  # list[list[str]] total-mode cleaned
        self.tags = tags    # list[list[str]] tags-mode cleaned
        # total-mode text with the spaces taken out, for spaceless_match
        self.spaceless = [[line.replace(" ", "") for line in chapter] for chapter in total]
        # Each chapter's spaceless lines in one string, for a fast first check.
        self.spaceless_chapters = ["\n".join(chapter) for chapter in self.spaceless]

    def __getitem__(self, idx):
        return self.raw[idx]

    def __len__(self):
        return len(self.raw)

    def __iter__(self):
        return iter(self.raw)


# Modes for short-fragment lookups: punctuation is kept, but hyphens become spaces so
# a fic's "Half Blood" matches the book's "Half-Blood" (see clean_fragment).
LOOKUP_TAGS_MODES = ["tags", "hyphens"]

# Hyphen characters: ASCII, Unicode hyphen, non-breaking hyphen.
HYPHENS = ("-", "\u2010", "\u2011")

# An ellipsis as either a fic or the book writes it ("...", ". . .", "…", "[...]"), and
# the word it becomes in clean_ellipses, so cleaning keeps track of where it was.
ANY_ELLIPSIS = re.compile(r"\[?(?:\.\s?){3,}\]?|…+")
ELLIPSIS_MARK = "zzellipsiszz"


# Curly quote marks, and the straight mark each becomes in straighten_quotes.
CURLY_DOUBLES = "“”"
CURLY_SINGLES = "‘’"
# Share of a fic's quote marks of one kind (double or single) that must be straight
# before the book's are straightened to match.
STRAIGHT_SHARE = 0.95


def quote_style(texts):
    """(straight_doubles, straight_singles) for a fic's texts: whether it writes that
    kind of mark straight nearly always (STRAIGHT_SHARE). False when it has none."""
    counts = {"\"": 0, "'": 0, "doubles": 0, "singles": 0}
    for text in texts:
        counts["\""] += text.count('"')
        counts["'"] += text.count("'")
        counts["doubles"] += sum(text.count(mark) for mark in CURLY_DOUBLES)
        counts["singles"] += sum(text.count(mark) for mark in CURLY_SINGLES)

    def straight(plain, curly):
        return plain > 0 and plain >= STRAIGHT_SHARE * (plain + curly)
    return straight(counts["\""], counts["doubles"]), straight(counts["'"], counts["singles"])


def straighten_quotes(text, doubles=False, singles=False):
    """text with its curly double and/or single quote marks made straight."""
    if doubles:
        for mark in CURLY_DOUBLES:
            text = text.replace(mark, '"')
    if singles:
        for mark in CURLY_SINGLES:
            text = text.replace(mark, "'")
    return text


def make_book_array(htmls, args=None, straighten=(False, False)):
    """Build raw and pre-cleaned book arrays from epub HTML items.

    Pre-cleaning at load time means lookup_fragments can compare against
    already-cleaned strings rather than re-cleaning on every call.

    straighten is (doubles, singles), from the fic's quote_style: the book's curly
    marks of each kind are made straight, so restored text matches a fic that writes
    them straight. Every comparison treats curly and straight marks alike, so this
    only changes what's output.
    """
    if args is None:
        class _DefaultArgs:
            punctuation = False
        args = _DefaultArgs()

    raw = []
    total_clean = []
    tags_clean = []

    for item in htmls:
        soup = BeautifulSoup(item.get_content(), 'html.parser')
        raw_paras, total_paras, tags_paras = [], [], []
        for para in soup.find_all("p"):
            text = straighten_quotes(para.get_text(), *straighten)
            raw_paras.append(text)
            total_paras.append(clean_fragment(args, text, ["total"]))
            tags_paras.append(clean_fragment(args, text, LOOKUP_TAGS_MODES))
        raw.append(raw_paras)
        total_clean.append(total_paras)
        tags_clean.append(tags_paras)

    return BookArrays(raw, total_clean, tags_clean)


def lookup_fragments(args, fragment, arrays, preferred_chapter=None):
    # instances = [ (chap, line) tuples for all matches]
    instances = []
    long_fragment = len(fragment.split(" ")) > 3
    modes = ["total"] if long_fragment else LOOKUP_TAGS_MODES
    clean_fragment_str = clean_fragment(args, fragment, modes)
    # The fragment must start at a word boundary, so "he said" doesn't match inside
    # "she said". Its end may stop mid-word: fics drop letters ("think" for the
    # book's "thinking"), and get_end_start_pos allows the same when trimming.
    pattern = re.compile(r"(?<!\w)" + re.escape(clean_fragment_str))

    def _matches(clean_line):
        # A plain substring test rules out nearly every line fast; the lookbehind
        # stops re from using its own literal scan, so it only runs on candidates.
        return clean_fragment_str in clean_line and pattern.search(clean_line) is not None

    # Use pre-cleaned arrays when available (BookArrays), otherwise compute per line.
    precleaned = (arrays.total if long_fragment else arrays.tags) if isinstance(arrays, BookArrays) else None

    def _clean_line(x, y, raw_line):
        if precleaned is not None:
            return precleaned[x][y]
        return clean_fragment(args, raw_line, modes)

    # Search the preferred chapter first; return immediately on a hit.
    if preferred_chapter is not None and preferred_chapter != -1:
        for y, line in enumerate(arrays[preferred_chapter]):
            clean_line = _clean_line(preferred_chapter, y, line)
            if _matches(clean_line):
                instances.append((preferred_chapter, y))
        if instances:
            return instances

    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            clean_line = _clean_line(x, y, line)
            if _matches(clean_line):
                instances.append((x, y))

    if not instances:
        instances = spaceless_lookup(args, fragment, arrays, preferred_chapter)

    return instances

def find_spaceless(line_tokens, frag_tokens):
    """Second attempt at matching, ignoring where the spaces fall.

    A fic may join words the book hyphenates ("nonmortal" for "non-mortal") or split
    ones the book joins ("pile up" for "pileup"), and token-for-token matching misses
    both. Compares the two with every space removed, accepting only a match that
    starts at the beginning of a line token, so "he" can't match inside "she".
    Returns (first_token, last_token) indexes into line_tokens, or None.
    """
    target = "".join(frag_tokens)
    if not target:
        return None
    joined = "".join(line_tokens)
    owner, starts = [], set()
    for index, token in enumerate(line_tokens):
        starts.add(len(owner))
        owner.extend([index] * len(token))
    position = joined.find(target)
    while position != -1:
        if position in starts:
            return owner[position], owner[position + len(target) - 1]
        position = joined.find(target, position + 1)
    return None


def spaceless_lookup(args, fragment, arrays, preferred_chapter=None):
    """lookup_fragments' fallback: instances found by find_spaceless, in total mode."""
    frag_tokens = clean_fragment(args, fragment, ["total"]).split()
    target = "".join(frag_tokens)
    if not target:
        return []
    spaceless = arrays.spaceless if isinstance(arrays, BookArrays) else None
    total = arrays.total if isinstance(arrays, BookArrays) else None

    def _search(x):
        # Most lookups that reach here find nothing; rule a chapter out in one go.
        if isinstance(arrays, BookArrays) and target not in arrays.spaceless_chapters[x]:
            return []
        found = []
        for y, line in enumerate(arrays[x]):
            squashed = spaceless[x][y] if spaceless is not None else None
            clean_line = total[x][y] if total is not None else clean_fragment(args, line, ["total"])
            if squashed is None:
                squashed = clean_line.replace(" ", "")
            # Cheap check first; the token-start check only runs on a hit.
            if target in squashed and find_spaceless(clean_line.split(), frag_tokens) is not None:
                found.append((x, y))
        return found

    if preferred_chapter is not None and preferred_chapter != -1:
        found = _search(preferred_chapter)
        if found:
            return found
    return [hit for x in range(len(arrays)) for hit in _search(x)]


def clean_ellipses(args, text):
    """Total-mode text with each ellipsis kept as ELLIPSIS_MARK."""
    return clean_fragment(args, ANY_ELLIPSIS.sub(f" {ELLIPSIS_MARK} ", text), ["total"])


def book_ellipsis_lines(args, arrays):
    """(chapter, line, clean_ellipses text) for every book paragraph with an ellipsis.
    Cached on a BookArrays; worked out afresh for a plain list."""
    cached = getattr(arrays, "_ellipsis_lines", None)
    if cached is not None:
        return cached
    lines = [(x, y, clean_ellipses(args, line))
             for x, chapter in enumerate(arrays) for y, line in enumerate(chapter)
             if ANY_ELLIPSIS.search(line)]
    if isinstance(arrays, BookArrays):
        arrays._ellipsis_lines = lines
    return lines


def find_book_ellipsis(args, sentence, arrays):
    """Where the book has the whole of sentence, its ellipses included, or None.

    A fic sometimes quotes a line that has an ellipsis in the book itself ('"But..."
    Annabeth spoke.' for '“But . . .” Annabeth spoke.'). Then nothing was cut, and the
    ellipsis isn't a gap to fill. Requiring the book's ellipsis in the same place
    keeps a real gap from passing for one.
    """
    target = clean_ellipses(args, sentence)
    if ELLIPSIS_MARK not in target or not target.replace(ELLIPSIS_MARK, "").strip():
        return None
    pattern = re.compile(r"(?<!\w)" + re.escape(target) + r"(?!\w)")
    for x, y, line in book_ellipsis_lines(args, arrays):
        if target in line and pattern.search(line):
            return (x, y)
    return None


# mode: "total" = clean completely, tags = remove tags and fix punc, punc = keep punctuation, "case": total mode, but preserve letter case,
# "hyphens" = turn hyphens into spaces (already done whenever punctuation is stripped).
def clean_fragment(args, line, modelist):
    string = line
    if "tags" in modelist:
        string = re.sub("[<][^<>]+[>]", "", string)
        string = re.sub("\n", "", string)

    string = re.sub("“", "\"", string)
    string = re.sub("”", "\"", string)
    string = re.sub("‘", "\'", string)
    string = re.sub("’", "\'", string)
    string = string.replace(u'\xa0', u' ')
    string = string.replace("\n", " ")

    stripping = "total" in modelist or "case" in modelist or (args.punctuation and "punc" not in modelist)

    # Hyphens become spaces for comparison, so "Half-Blood" and a fic's "Half Blood"
    # clean the same instead of "halfblood" vs "half blood". Only in comparison-only
    # modes: "punc" text is output or split into words that align with book words.
    if stripping or "hyphens" in modelist:
        for hyphen in HYPHENS:
            string = string.replace(hyphen, " ")

    string_parts = string.split(" ")
    non_empty = []
    for part in string_parts:
        if part != "":
            non_empty.append(part)

    string = " ".join(non_empty)


    if stripping:
        # Normalise dashes and ellipsis characters to spaces so adjacent words don't
        # merge (e.g. "sword—Mr." → "sword Mr", "lie...try" → "lie try").
        string = string.replace("…", " ").replace("—", " ").replace("–", " ").replace("--", " ")
        string = re.sub(r'\.{2,}', ' ', string)
        # Strip non-alphanumeric characters, keeping spaces.
        tokens = []
        for letter in string:
            if letter.isalnum() or letter == " ":
                tokens.append(letter)
            if "total" not in modelist and letter in ",.?!":
                tokens.append(letter)

        string = "".join(tokens)

    if "total" in modelist:
        string = string.lower()

    # Remove any trailing whitespace from either end.
    string = string.strip()

    # Remove any extra whitespace.
    words = string.split(" ")
    string = " ".join(words)
    string = re.sub("[ ]+", " ", string)


    return string

# Swap unwanted regex1 for equivalent regex2.
def substitute(line, regex1, regex2):
    return re.sub(regex1, regex2, line)
