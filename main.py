#!/usr/bin/env python3

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

from book_functions import prepare_ebooks, get_heading, parse_xhtml, get_tag_action, do_book_binding
from search import lookup_fragment, clean_fragment

# TODO Right now we're just handling whole line-for-line substitutions, but we should later add
# functionality for partial-line substitutions - i.e. ones where one side of the quote is bounded
# by original text.

"""

-> Implement the three levels of fragment instance selection: (if applicable) start and end chapter matching, (if applicable) chapter_index checking, (intra-chapter) adjacency matching.
-> Play around with changing the level of cleaning we do to fragments => see how this affects quality control and missed quotes. (We want to err on the side of catching more, since we can
    wittle down later.
-> Figure out getting ebooklib css working.
-> Revisit how deeply to go into tags so we don't loose whole-line markings of stuff like italics for quote lines.

"""


source_title = "testdata/lorixjake_tlt.epub"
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
    print(f"<<<<<<<<<<<<<<<<<<<< {heading} >>>>>>>>>>>>>>>>>>>>")

    chapter = epub.EpubHtml(title=heading, file_name=filename, lang='en')
    chapter.set_content(innards)
 

    return chapter


def do_ellipses(item, percy, soup):
    # Given chapter soup and the percy arrays, find all ellipses lines and switch to full quotes.
    prev_array = -1

    text = item.get_content().decode('utf-8')
    
    lines = parse_xhtml(text)
    final = []

    chapters = {}

    for line in lines:
        m0 = re.search("[<]p class[=]", line)
        if m0 == None:
            cleaned = clean_fragment(line, "punc")
            final.append(cleaned)
            continue

        regex = "[ ]?[\[]?([.][.][.]+|…)[\]]?[ ]?"
        m1 = re.search(regex, line)
        if m1 == None:

            final.append(line)
            continue

        tags = get_tags(line)

        
        raw_tokens = re.split(regex, line)
        tokens = []
        empties = 0
        for i, token in enumerate(raw_tokens):
            fragment = clean_fragment(token, "total")
            if fragment == "" and i == 1:
                continue

            tokens.append(fragment)
      
        instances = get_instances(tokens, percy)
        if no_instances(instances[0]) and no_instances(instances[1]):
            final.append(line)
            continue

        sentence = clean_fragment(line, "tags")
        # Note: we will only really need to pass sentence into assemble line if we are 
        # Considering the embedded case.
        final_lines, given_chapter = assemble_line(instances, percy, get_biggest_key(chapters), sentence) 
        if given_chapter != -1:
            chapters = add_to_key(chapters, given_chapter)

        # Notes for Embedded Case:
        # Let us imagine we have found the right 
        # Sub into the ellipsis part of the thing, so you have <start><fragment><end>
        # re.sub("[ ]?[\[]?([.][.][.]+|…)[\]]?[ ]?", fragment, blahhhhGH)

        for p_line in final_lines:
            full_line = tags[0] + p_line + tags[1]
            final.append(full_line)

    new_chapter = list_to_string(final).encode('utf-8')

    return new_chapter


def add_to_key(chapters, key):
    if chapters.get(key) == None:
        chapters[key] = 1
    else:
        chapters[key] += 1

    return chapters

def get_biggest_key(chapters):
    if chapters == {}:
        return -1
    else:
        return max(chapters, key=chapters.get)


def assemble_line(instances, percy, chapter_index, initial_line):
    final_lines = []

    start_instances = instances[0]
    finish_instances = instances[1]
        
    start_pos, finish_pos = choose_instances(start_instances, finish_instances)

    chapter = start_pos[0]
    start = start_pos[1]
    finish = finish_pos[1]


    if start == finish:
        final_lines = [percy[chapter][start]]
    else: 
        for line in percy[chapter][start:finish + 1]:
            final_lines.append(line)

    if chapter_index != -1 and chapter_index != chapter:
        # The cases we're getting for this are those in which the start and end fragments both have
        # several options - we might trial something.
        print(f"Chapter: {chapter}.")
        print(f"Start: {start}.")
        print(f"finish: {finish}.")
        print(f"Initial line: {initial_line}", end="")
        print(f"Result: {percy[chapter][start]}")
        print()
        return [initial_line], -1
    

    return final_lines, chapter


def choose_instances(start_instances, finish_instances):
    start_pos = -1
    finish_pos = -1

    # TODO Consider cases of multiple instances - for now, we're just choosing best case by
    # if start and end are in the same chapter.

    # Distinguish instances to find the right ones for this quote.
    if no_instances(start_instances):
        # Just consider finish instances for the entire thing.
        start_pos = finish_instances[0]
        finish_pos = finish_instances[0]
    elif no_instances(finish_instances):
        start_pos = start_instances[0]
        finish_pos = start_instances[0]
    elif len(start_instances) > 1 and len(finish_instances) == 1:
        found = False
        for start in start_instances:
            if check_same_chapter(start, finish_instances[0]):
                start_pos = start
                finish_pos = finish_instances[0]
                found = True
                break
        
        if not found:
            start_pos = finish_instances[0]
            finish_pos = finish_instances[0]

    elif len(finish_instances) > 1 and len(start_instances) == 1:
        found = False
        for finish in finish_instances:
            if check_same_chapter(start_instances[0], finish):
                start_pos = start_instances[0]
                finish_pos = finish
                found = True
                break
        
        if not found:
            start_pos = start_instances[0]
            finish_pos = start_instances[0]
    elif len(start_instances) == 1 and len(finish_instances) == 1:
        if check_same_chapter(start_instances[0], finish_instances[0]):
            start_pos = start_instances[0]
            finish_pos = finish_instances[0]
        else:
            start_pos = start_instances[0]
            finish_pos = start_instances[0]
    else:
        # TODO Case where there are multiple alternatives of both.
        if check_same_chapter(start_instances[0], finish_instances[0]):
            start_pos = start_instances[0]
            finish_pos = finish_instances[0]
        else:
            start_pos = start_instances[0]
            finish_pos = start_instances[0]

    return start_pos, finish_pos

def no_instances(instances):
    if instances == None or instances == []:
        return True
    return False

def check_same_chapter(start_pos, finish_pos):
    if start_pos[0] == finish_pos[0]:
        return True

    return False


def find_common_chapters(start_instances, finish_instances):
    good_starts = []
    good_finishes = []

    # Iterate over start_instances
    for start in start_instances:
        # Iterate over finish instances
        for finish in finish_instances
            # If finish_instance[0] == start_instance[chapter]:
            if finish[0] == start[0]
                # These two share a chapter.
                good_starts.append(start)
                good_finishes.append(finish)
    
    return good_starts, good_finishes

def get_instances(tokens, percy):
    if len(tokens) != 2:
        return None, None

    #print(f"Tokens[0]: {tokens[0]}")
    #print(f"Tokens[1]: {tokens[1]}")

    if tokens[0] != "" and tokens[1] != "":
        start_instances = lookup_fragment(tokens[0], percy)
        finish_instances = lookup_fragment(tokens[1], percy)
    elif tokens[0] == "":
        start_instances = None
        finish_instances = lookup_fragment(tokens[1], percy)
    elif tokens[1] == "":
        start_instances = lookup_fragment(tokens[0], percy)
        finish_instances = None
    else:
        start_instances = None
        finish_instances = None

    #print(f"SI: {start_instances}, FI: {finish_instances}")

    return start_instances, finish_instances

def list_to_string(lines):
    string = ""

    for line in lines:
        string = string + line

    return string

# From a line, get the start and end tags.
def get_tags(line):
    unequals = []

    tags = re.findall("[<][^<>]+[>]", line, re.DOTALL)
  
    found = False
    index = 0
    while not found:
        action = get_tag_action(tags[index])
        if action == "p":
            found = True
        else:
            index += 1

    start_tags = tags[0:index + 1]
    end_tags = tags[len(tags) - 1 - index:len(tags)]

    start = "".join(start_tags)
    end = "".join(end_tags)


    return start, end



if __name__ == "__main__":
    main()
