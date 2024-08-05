#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

from book_functions import prepare_ebooks, get_heading, parse_xhtml, do_book_binding

"""

After that, we'll encapsulate this in a shell script that will copy over the metadata files from the
original epub and zip it up again. Then we'll test that - that'd be a lot easier than trying to
rebuild everything from scratch.
[Noe: we may need to find an epub-specific zipping and unzipping tool. Do .xhtml stuff first.

"""

source_title = "testdata/Character_is_Destiny.epub"
percy_title = "testdata/tlt.epub"

def main():
    # source_htmls, percy are both lists
    book, source_htmls, percy = prepare_ebooks(source_title, percy_title)

    book, toc, spine = process_chapters(book, source_htmls, percy)

    do_book_binding(book, toc, spine)


def process_chapters(book, source_htmls, percy):
    toc = []
    spine = ['nav']
    for item in source_htmls:
        chapter = copy_chapter(item, percy)

        book.add_item(chapter)
        toc.append(chapter)
        spine.append(chapter)

    return book, toc, spine

def copy_chapter(item, percy):
    soup = BeautifulSoup(item.get_content(), 'html.parser')

    filename = item.get_name()
    heading = get_heading(soup, filename)
    innards = do_ellipses(item, percy, soup)

    chapter = epub.EpubHtml(title=heading, file_name=filename, lang='en')
    chapter.set_content(innards)
    
    return chapter


def do_ellipses(item, percy, soup):
    """Given chapter soup and the percy arrays, find all ellipses lines and switch to full quotes."""
    prev_array = -1

    text = item.get_content().decode('utf-8')
    
    lines = parse_xhtml(text)
    final = []

    for line in lines:
        m0 = re.search("[<]p class[=]", line)
        if m0 == None:
            final.append(line)
            continue

        regex = "([.][.][.]+|…)"
        m1 = re.search(regex, line)
        if m1 == None:
            final.append(line)
            continue

        tags = get_tags(line)

        tokens = re.split(regex, line)
        print()
        print(line)

        


    # Iterate over all 'p' in soup.

    # Check for ellipses.

    # In ellipsis cases, do_search them.

    # TODO Remove this line when things are finished.
    return item.get_content()

def get_tags(line):
    unequals = []

    for index, letter in enumerate(line):
        if letter in ["<", ">"]:
            unequals.append(index)

    for index in range(0, len_unequals, 2):
        # We want to check for every > if the space between it and the next < has any alphanumeric characters.


def do_search():
    pass    



if __name__ == "__main__":
    main()
