#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import sys

from search import make_book_array, quote_style

OPENING = 0
CLOSING = 1
COMPLETE = 2

special = ["?xml", "!DOCTYPE", "html", "head", "body", "div"]

def prepare_ebooks(fic_filename, book_filename, args=None):
    fic_epub = epub.read_epub(fic_filename) # This is the reading-the-books fic.
    book_epub = epub.read_epub(book_filename) # This is the book reference material.

    output = epub.EpubBook()
    set_metadata(output, fic_epub)

    fic_htmls = [item for item in fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)
                 if not isinstance(item, epub.EpubNav)]
    book_htmls = book_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)

    # Restored book text follows the fic's quote style (see quote_style).
    straighten = quote_style(BeautifulSoup(item.get_content(), "html.parser").get_text()
                             for item in fic_htmls)
    if args is not None and getattr(args, "verbose", False) and any(straighten):
        print(f"Straightening the book's quote marks (doubles, singles): {straighten}")
    book = make_book_array(book_htmls, args, straighten)

    return output, fic_htmls, book


def set_metadata(output, fic):
    output.set_identifier(fic.get_metadata('DC', 'identifier')[0][0])
    output.set_title(fic.get_metadata('DC', 'title')[0][0])
    output.set_language('en')

    output.add_author(fic.get_metadata('DC', 'creator')[0][0])

def get_heading(soup, name):
    for i in range(1, 7):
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
    held = None # held = None, or held = index in unequals of "<" of open tag.
    for index in range(0, len(unequals), 2):
        held, line = do_tag(text, unequals, index, held)

        if line:
            lines.append(line)

    return lines



def do_tag(text, unequals, index, held):
    if held is not None:
        held_start, held_finish, held_innards, held_tokens = get_helds(unequals, held, text)

    start = unequals[index]
    finish = unequals[index + 1]

    tag_type = get_tag_type(text[start + 1:finish])
    innards = get_innards(text, tag_type, start, finish)

    tokens = innards.split(" ")

    # If we have a current held:
    if held is not None:
        # If it's an opening, ignore it.
        if tag_type == OPENING:
            return held, None
        # If it's a closing, check if it's the right one - if so, mark the end of line.
        elif tag_type == CLOSING:
            if tokens[0] == held_tokens[0]:
                line = make_line(text, held_start, finish)
                return None, line
            # If not, continue.
            else:
                return held, None

        # Else:
        else:
            # This should be encapsulated in the held line, so continue.
            return held, None
    # If not:
    else:
        # If it's an opening and not in special cases:
        if tag_type == OPENING and tokens[0] not in special:
            # Make this held, continue.
            return index, None
        # If it's an opening and in special cases:
        elif tag_type == OPENING:
            # Check if it's "div class="endnote-link" - if so, make this held, cont.
            if innards == "div class=\"endnote-link\"":
                return index, None

            # Make this a line of its own.
            line = make_line(text, start, finish)
            return None, line
        # If it's a closing:
        elif tag_type == CLOSING:
            # Make this a line of its own.
            line = make_line(text, start, finish)
            return None, line

        # If it's a complete:
        else:
            # Make this a line of its own.
            line = make_line(text, start, finish)
            return None, line

def get_helds(unequals, held, text):
    held_start = unequals[held]
    held_finish = unequals[held + 1]

    held_innards = text[held_start + 1: held_finish]
    held_tokens = held_innards.split(" ")

    return held_start, held_finish, held_innards, held_tokens


def make_line(text, start, finish):
    return text[start:finish + 1]

def get_tag_type(innards):
    # Comments (e.g. AO3's <!--chapter content-->) have no closing tag, so treating
    # one as an opening tag would hold it forever and swallow the rest of the chapter.
    if innards.startswith("!--"):
        return COMPLETE
    elif innards[0] == "/":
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
    tag_type = get_tag_type(tag[1:-1])
    innards = get_innards(tag, tag_type, 0, len(tag) - 1)
    tokens = innards.split(" ")
    return tokens[0]

def do_book_binding(output, toc, spine, ellipsis_filename):
    output.toc = toc
    output.spine = spine

    output.add_item(epub.EpubNcx())
    output.add_item(epub.EpubNav())

    epub.write_epub(ellipsis_filename, output)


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


def print_all_items(output):
    all_items = output.get_items()
    for item in all_items:
        print('==================================')
        print('NAME : ', item.get_name())
    print('==================================')




if __name__ == "__main__":
    fic_epub = epub.read_epub("testdata/lorixjake_tlt.epub") # This is the reading-the-books story.
    fic_htmls = fic_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    print_htmls(fic_htmls)

