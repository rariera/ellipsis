#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import sys

from search import make_book_array

source_title = "testdata/The_Serving_of_Servants.epub"

def prepare_ebooks(source_title, percy_title):
    source_epub = epub.read_epub(source_title) # This is the reading-the-books story.
    percy_epub = epub.read_epub(percy_title) # This is the Percy Jackson reference material.

    book = epub.EpubBook()
    set_metadata(book, source_epub)

    source_htmls = source_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    percy_htmls = percy_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)

    
    percy = make_book_array(percy_htmls)

    return book, source_htmls, percy


def set_metadata(book, source):
    book.set_identifier(source.get_metadata('DC', 'identifier')[0][0])
    book.set_title(source.get_metadata('DC', 'title')[0][0])
    book.set_language('en')

    book.add_author(source.get_metadata('DC', 'creator')[0][0])

def get_heading(soup, name):
    for i in range(6):
        tag = "h" + str(i)
        heading = soup.find_all(tag)
        if len(heading) > 0:
            return heading[0].get_text()

    print(f"Error: No heading found for chapter {name}.", file=sys.stderr)

def parse_xhtml(text):
    unequals = []

    for index, letter in enumerate(text):
        if letter in ["<", ">"]:
            unequals.append(index)

    for index in range(0, len(unequals), 2):
        start = unequals[index]
        finish = unequals[index + 1]
        print(text[start:finish + 1])


def do_book_binding(book, toc, spine):
    book.toc = toc
    book.spine = spine

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    stylesheet = stylesheet_css()
    book.add_item(stylesheet)
    """
    nav = nav_css()
    book.add_item(nav)
    """

    epub.write_epub('test.epub', book)


def print_htmls(htmls):
    for item in htmls:
        soup = BeautifulSoup(item.get_content(), 'html.parser')
        print('==================================')

        headings = [soup.find_all('h2')]
        for heading in headings:
            print(heading)

        print('----------------------------------')

        text = [para for para in soup.find_all('p')]
        for line in text:
            print(line)

        print('==================================')


def print_all_items(book):
    all_items = book.get_items()
    for item in all_items:
        print('==================================')
        print('NAME : ', item.get_name())
    print('==================================')


def nav_css():
    filename = "css/nav.css"
    try:
        file = open(filename, "r")
        contents = file.read()
        file.close()
    except IOError:
        print(f"Could not read file: {filename}")
        exit(1)
    nav = epub.EpubItem(uid="style_nav", file_name="style/nav.css", media_type="text/css", content=contents)

    return nav

def stylesheet_css():
    filename = "css/stylesheet.css"
    try:
        file = open(filename, "r")
        contents = file.read()
        file.close()
    except IOError:
        print(f"Could not read file: {filename}")
        exit(1)
    stylesheet = epub.EpubItem(uid="css", file_name="style/stylesheet.css", media_type="text/css", content=contents)

    return stylesheet


if __name__ == "__main__":
    source_epub = epub.read_epub(source_title) # This is the reading-the-books story.
    source_htmls = source_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    print_htmls(source_htmls)

