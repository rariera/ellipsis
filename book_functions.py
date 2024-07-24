#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup

from search import make_book_array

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

        text = [para.get_text() for para in soup.find_all('p')]
        for line in text:
            print(line)

        print('==================================')


def print_all_items(book):
    all_items = book.get_items()
    for item in all_items:
        print('==================================')
        print('NAME : ', item.get_name())
    print('==================================')


def get_heading(soup, name):
    heading1 = soup.find_all('h1')
    if len(heading1) > 0:
        return heading1[0].get_text()
    heading2 = soup.find_all('h2')
    if len(heading2) > 0:
        return heading2[0].get_text()
    else:
        print(f"Error: No heading found for chapter {name}.")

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


