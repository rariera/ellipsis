#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

title = "testdata/tlt.epub"

def make_book_array(htmls):
    """
    arrays = [<list1>, ...], where each internal list is a list of all lines in that html.
    """
    arrays = []

    for item in htmls:
        soup = BeautifulSoup(item.get_content(), 'html.parser')
        paras = []
        for para in soup.find_all("p"):
            paras.append(para.get_text())
            
        arrays.append(paras)

    return arrays
        

def lookup_fragments(args, fragment, arrays, preferred_chapter=None):
    # instances = [ (chap, line) tuples for all matches]
    instances = []
    long_fragment = len(fragment.split(" ")) > 3
    clean_fragment_str = clean_fragment(args, fragment, ["total"] if long_fragment else ["tags"])

    # Search the preferred chapter first; return immediately on a hit.
    if preferred_chapter is not None and preferred_chapter != -1:
        for y, line in enumerate(arrays[preferred_chapter]):
            if long_fragment:
                clean_line = clean_fragment(args, line, ["total"])
                if re.findall(clean_fragment_str, clean_line):
                    instances.append((preferred_chapter, y))
            else:
                clean_line = clean_fragment(args, line, ["tags"])
                if clean_fragment_str in clean_line:
                    instances.append((preferred_chapter, y))
        if instances:
            return instances

    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            if long_fragment:
                clean_line = clean_fragment(args, line, ["total"])

                m = re.findall(clean_fragment_str, clean_line)
                if m == []:
                    continue
                else:
                    instances.append((x, y))
            else:
                clean_line = clean_fragment(args, line, ["tags"])

                if clean_fragment_str not in clean_line:
                    continue
                else:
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
        # Normalise dashes and the horizontal ellipsis character to spaces so
        # adjacent words don't merge (e.g. "sword—Mr." → "sword Mr", "Maybe…I" → "Maybe I").
        string = string.replace("…", " ").replace("—", " ").replace("–", " ").replace("--", " ")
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
        
    # Remove any trailing whitespacefrom either end.    
    string = string.strip()

    # Remove any extra whitespace.
    words = string.split(" ")
    string = " ".join(words)
    string = re.sub("[ ]+", " ", string)


    return string

# Swap unwanted regex1 for equivalent regex2.
def substitute(line, regex1, regex2):
    return re.sub(regex1, regex2, line)

