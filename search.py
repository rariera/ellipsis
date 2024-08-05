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
        

def print_ten(chapter):
    count = 0
    for item in chapter:
        if count > 10:
            break

        print(f"item: {item}.")
        count += 1

def lookup_fragment(arrays, fragment):
    # instances = [ (chap, line) tuples for all matches]
    instances = []
    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            m = re.findall(fragment, line.get_text())
            if m == None:
                continue
            else:
                instances.append((x, y))

    return instances

# TODO Add mode stuff.
# mode: True = clean completely, False = just change problematic punctuation.
def clean_fragment(line, mode):
    # Send to lower.
    line = line.lower()

    # Use re.findall() to split into tokens of just [A-Za-z0-9], stripping out punctuation.
    tokens = re.findall("A-Za-z0-9", line)

    # String back together. ;)
    final_str = " ".join(tokens)

    return final_str


if __name__ == "__main__":
    thief = epub.read_epub(title)
    htmls = thief.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    arrays = make_book_array(htmls)

    fragment = "why I was too lazy to study for spelling tests"
    lookup_fragment(arrays, fragment)

