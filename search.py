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

    def __getitem__(self, idx):
        return self.raw[idx]

    def __len__(self):
        return len(self.raw)

    def __iter__(self):
        return iter(self.raw)


def make_book_array(htmls, args=None):
    """Build raw and pre-cleaned book arrays from epub HTML items.

    Pre-cleaning at load time means lookup_fragments can compare against
    already-cleaned strings rather than re-cleaning on every call.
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
            text = para.get_text()
            raw_paras.append(text)
            total_paras.append(clean_fragment(args, text, ["total"]))
            tags_paras.append(clean_fragment(args, text, ["tags"]))
        raw.append(raw_paras)
        total_clean.append(total_paras)
        tags_clean.append(tags_paras)

    return BookArrays(raw, total_clean, tags_clean)


def lookup_fragments(args, fragment, arrays, preferred_chapter=None):
    # instances = [ (chap, line) tuples for all matches]
    instances = []
    long_fragment = len(fragment.split(" ")) > 3
    clean_fragment_str = clean_fragment(args, fragment, ["total"] if long_fragment else ["tags"])

    # Use pre-cleaned arrays when available (BookArrays), otherwise compute per line.
    precleaned = (arrays.total if long_fragment else arrays.tags) if isinstance(arrays, BookArrays) else None

    def _clean_line(x, y, raw_line):
        if precleaned is not None:
            return precleaned[x][y]
        return clean_fragment(args, raw_line, ["total"] if long_fragment else ["tags"])

    # Search the preferred chapter first; return immediately on a hit.
    if preferred_chapter is not None and preferred_chapter != -1:
        for y, line in enumerate(arrays[preferred_chapter]):
            clean_line = _clean_line(preferred_chapter, y, line)
            if long_fragment:
                if re.findall(clean_fragment_str, clean_line):
                    instances.append((preferred_chapter, y))
            else:
                if clean_fragment_str in clean_line:
                    instances.append((preferred_chapter, y))
        if instances:
            return instances

    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            clean_line = _clean_line(x, y, line)
            if long_fragment:
                if re.findall(clean_fragment_str, clean_line):
                    instances.append((x, y))
            else:
                if clean_fragment_str not in clean_line:
                    continue
                instances.append((x, y))

    return instances

# mode: "total" = clean completely, tags = remove tags and fix punc, punc = keep punctuation, "case": total mode, but preserve letter case.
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

    string_parts = string.split(" ")
    non_empty = []
    for part in string_parts:
        if part != "":
            non_empty.append(part)

    string = " ".join(non_empty)


    if "total" in modelist or "case" in modelist or (args.punctuation and "punc" not in modelist):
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
