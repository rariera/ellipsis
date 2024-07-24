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
            paras.append(para)
            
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
    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            m = re.findall(fragment, line.get_text())
            if m == None:
                continue

            for thing in m:
                print(f"[{x}, {y}], '{thing}'\n\n{line.get_text()}")

def clean_fragment(fragment):
    # TODO Clean fragment of stuff we don't care about in our checking.
    return fragment


if __name__ == "__main__":
    thief = epub.read_epub(title)
    htmls = thief.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    arrays = make_book_array(htmls)

    fragment = "why I was too lazy to study for spelling tests"
    lookup_fragment(arrays, fragment)

