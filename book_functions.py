#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import sys

from search import make_book_array

OPENING = 0
CLOSING = 1
COMPLETE = 2

special = ["?xml", "!DOCTYPE", "html", "head", "body", "div"]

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
    return "Chapter X"

def parse_xhtml(text):
    unequals = []

    for index, letter in enumerate(text):
        if letter in ["<", ">"]:
            unequals.append(index)

    lines = []
    held = False # held = False, of held = index in unequals of "<" of open tag.
    for index in range(0, len(unequals), 2):
        held, line = do_tag(text, unequals, index, held)

        if line:
            lines.append(line)

    return lines



def do_tag(text, unequals, index, held):
    if held:
        held_start, held_finish, held_innards, held_tokens = get_helds(unequals, held, text)

    start = unequals[index]
    finish = unequals[index + 1]

    tag_type = get_tag_type(text[start + 1:finish])
    innards = get_innards(text, tag_type, start, finish)

    tokens = innards.split(" ")
    
    # If we have a current held:
    if held:
        # If it's an opening, ignore it.
        if tag_type == OPENING:
            return held, False
        # If it's a closing, check if it's the right one - if so, mark the end of line.
        elif tag_type == CLOSING:
            if tokens[0] == held_tokens[0]:
                line = make_line(text, held_start, finish)
                return False, line
            # If not, continue.
            else:
                return held, False

        # Else:
        else:
            # This should be encapsulated in the held line, so continue.
            return held, False
    # If not:
    else:
        # If it's an opening and not in special cases:
        if tag_type == OPENING and tokens[0] not in special:
            # Make this held, continue.
            return index, False
        # If it's an opening and in special cases:
        elif tag_type == OPENING:
            # Check if it's "div class="endnote-link" - if so, make this held, cont.
            if innards == "div class=\"endnote-link\"":
                return index, False

            # Make this a line of its own.
            line = make_line(text, start, finish)
            return False, line
        # If it's a closing:
        elif tag_type == CLOSING:
            # Make this a line of its own.
            line = make_line(text, start, finish)
            return False, line

        # If it's a complete:
        else:
            # Make this a line of its own.
            line = make_line(text, start, finish)
            return False, line

def get_helds(unequals, held, text):
    held_start = unequals[held]
    held_finish = unequals[held + 1]

    held_innards = text[held_start + 1: held_finish]
    held_tokens = held_innards.split(" ")

    return held_start, held_finish, held_innards, held_tokens


def make_line(text, start, finish):
    return text[start:finish + 1]

def get_tag_type(innards):
    if innards[0] == "/":
        return CLOSING
    elif innards[len(innards) - 1] == "/":
        return COMPLETE
    else:
        return OPENING

def get_innards(text, tag_type, start, finish):
    if tag_type == CLOSING:
        return text[start + 2:finish]
    elif tag_type == COMPLETE:
        return text[start + 1:finish - 1]
    else:
        return text[start + 1:finish]

# Given a tag, e.g. <p class=blah>, get action: p.
def get_tag_action(tag):
    tag_type = get_tag_type(tag)
    scoop = tag[1:len(tag) - 2]
    innards = get_innards(tag, tag_type, 0, len(tag) - 1)
    tokens = innards.split(" ")
    return tokens[0]

def do_book_binding(book, toc, spine, ellipsis_filename):
    book.toc = toc
    book.spine = spine

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    """
    stylesheet = stylesheet_css()
    book.add_item(stylesheet)
    nav = nav_css()
    book.add_item(nav)
    """

    epub.write_epub(ellipsis_filename, book)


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
    source_epub = epub.read_epub("testdata/lorixjake_tlt.epub") # This is the reading-the-books story.
    source_htmls = source_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    print_htmls(source_htmls)

