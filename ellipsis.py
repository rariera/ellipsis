#!/usr/bin/env python3

import os
import sys
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

from book_functions import prepare_ebooks, get_heading, parse_xhtml, get_tag_action, do_book_binding
from search import lookup_fragments, clean_fragment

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



def main(argv):
    if len(argv) == 3:
        source_title = argv[1]
        percy_title = argv[2]
    else:
        source_title = "testdata/lorixjake_tlt.epub"
        percy_title = "testdata/tlt.epub"


    check_files(source_title, percy_title)

    # source_htmls, percy are both lists
    book, source_htmls, percy = prepare_ebooks(source_title, percy_title)

    book, toc, spine = process_chapters(book, source_htmls, percy)

    do_book_binding(book, toc, spine)

def check_files(source_title, percy_title):
    if not os.path.exists(source_title):
        print(f"Error: source file {source_title} does not exist.", file=sys.stderr)
        exit(1)

    if not os.path.exists(percy_title):
        print(f"Error: arrays file {percy_title} does not exist.", file=sys.stderr)
        exit(1)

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


        # Check if this line contains an ellipsis.
        regex = "[ ]?[\\[]?([.][.][.]+|…)[\\]]?[ ]?"
        m1 = re.search(regex, line)
        if m1 == None:
            final.append(line)
            continue

        tags = get_tags(line)
        sentence = clean_fragment(line, "tags")

        # TODO Rejig this part - check for regex ellipsis in the parts, remove ellipses.
        # Then send the parts to lookup. We'll do cleanup upon delivery.
        tokens = get_fragments(sentence, regex)
        instances = get_instances(tokens, percy)
        if no_instances(instances[0]) and no_instances(instances[1]):
            print(f"Not Found: {sentence}")
            final.append(line)
            continue

        # Note: we will only really need to pass sentence into assemble line if we are 
        # Considering the embedded case.
        # TODO Figure out why sentence exists here and where it's going in general case?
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

# TODO Our fragment arrays can now contain more than two fragments. Implement this functionality
# elsewhere.
def get_fragments(line, regex):
    """Do basic line cleaning, split into fragments by regex."""
    
    raw_tokens = re.split(regex, line)
    tokens = []
    for i, token in enumerate(raw_tokens):
        m = re.search(regex, token)
        if m:
            continue
        tokens.append(token)
    return tokens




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
        biggest = max(chapters, key=chapters.get)
        if chapters[biggest] >= 5:
            return biggest
        else:
            return -1

def assemble_line(instances, percy, chapter_index, initial_line):
    final_lines = []

    start_instances = instances[0]
    finish_instances = instances[1]
        
    start_pos, finish_pos = choose_instances(start_instances, finish_instances, chapter_index)
    if start_pos == None or finish_pos == None:
        # TODO: flag these with prints for error checking!!
        print(f"Not Quality: {initial_line}", end="")
        print()
        return [initial_line], -1
    else:
        print("---")


    chapter = start_pos[0]
    start = start_pos[1]
    finish = finish_pos[1]


    if start == finish:
        final_lines = [percy[chapter][start]]
    else: 
        for line in percy[chapter][start:finish + 1]:
            final_lines.append(line)

    return final_lines, chapter


def choose_instances(start_instances, finish_instances, chapter_index):
    start_pos = -1
    finish_pos = -1

    # TODO Consider cases of multiple instances - for now, we're just choosing best case by
    # if start and end are in the same chapter.

    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    elif no_instances(start_instances):
        finish_instances = find_chapter_indexes(finish_instances, chapter_index)
    elif no_instances(finish_instances):
        start_instances = find_chapter_indexes(start_instances, chapter_index)
    else:
        start_instances, finish_instances = find_common_chapters(start_instances, finish_instances)
        start_instances = find_chapter_indexes(start_instances, chapter_index)
        finish_instances = find_chapter_indexes(finish_instances, chapter_index)
        # TODO Proximity checking.

    # Now choose first index of what's left.
    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    if no_instances(start_instances):
        # Just consider finish instances for the entire thing.
        start_pos = finish_instances[0]
        finish_pos = finish_instances[0]
    elif no_instances(finish_instances):
        start_pos = start_instances[0]
        finish_pos = start_instances[0]
    else:
        start_pos = start_instances[0]
        finish_pos = finish_instances[0]

    return start_pos, finish_pos

def no_instances(instances):
    if instances == None or instances == []:
        return True
    return False

def find_chapter_indexes(instances, chapter_index):
    if chapter_index == -1:
        # We don't yet have a valid chapter index found for this chapter.
        return instances

    good = []

    for instance in instances:
        if instance[0] == chapter_index:
            good.append(instance)

    return good


def find_common_chapters(start_instances, finish_instances):
    good_starts = []
    good_finishes = []

    # Iterate over start_instances
    for start in start_instances:
        # Iterate over finish instances
        for finish in finish_instances:
            if finish[0] == start[0]:
                # These two share a chapter.
                good_starts.append(start)
                good_finishes.append(finish)
    
    return good_starts, good_finishes

def get_instances(tokens, percy):
    if len(tokens) != 2:
        return None, None

    if tokens[0] != "" and tokens[1] != "":
        start_instances = lookup_fragments(tokens[0], percy)
        finish_instances = lookup_fragments(tokens[1], percy)
    elif tokens[0] == "":
        start_instances = None
        finish_instances = lookup_fragments(tokens[1], percy)
    elif tokens[1] == "":
        start_instances = lookup_fragments(tokens[0], percy)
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
    start_tags.append("<b>")
    end_tags = tags[len(tags) - 1 - index:len(tags)]
    end_tags.insert(0, "</b>")

    start = "".join(start_tags)
    end = "".join(end_tags)

    return start, end



if __name__ == "__main__":
    main(sys.argv)
