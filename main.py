#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup

from book_functions import prepare_ebooks, get_heading, do_book_binding

"""

After that, we'll encapsulate this in a shell script that will copy over the metadata files from the
original epub and zip it up again. Then we'll test that - that'd be a lot easier than trying to
rebuild everything from scratch.
[Note: we may need to find an epub-specific zipping and unzipping tool. Do .xhtml stuff first.

"""

source_title = "testdata/The_Serving_of_Servants.epub"
percy_title = "testdata/tlt.epub"

def main():
    # source, arrays are both lists
    book, source_htmls, percy = prepare_ebooks(source_title, percy_title)

    book, toc, spine = process_chapters(book, source_htmls, percy)

    do_book_binding(book, toc, spine)



def copy_chapter(item):
    soup = BeautifulSoup(item.get_content(), 'html.parser')

    filename = item.get_name()
    heading = get_heading(soup, filename)
    innards = item.get_content()

    chapter = epub.EpubHtml(title=heading, file_name=filename, lang='en')
    chapter.set_content(innards)
    
    return chapter

def process_chapters(book, source_htmls, percy):
    toc = []
    spine = ['nav']
    for item in source_htmls:
        chapter = copy_chapter(item)

        book.add_item(chapter)
        toc.append(chapter)
        spine.append(chapter)

    return book, toc, spine




if __name__ == "__main__":
    main()
