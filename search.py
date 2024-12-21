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

def lookup_fragments(fragment, arrays):
    # instances = [ (chap, line) tuples for all matches]
    instances = []
    for x, chapter in enumerate(arrays):
        for y, line in enumerate(chapter):
            # TODO Make alternate modes of comparing for different sized fragments. Diff cleaning.
            if (len(fragment.split(" ")) >= 3):
                fragment = clean_fragment(fragment, "total")
                clean_line = clean_fragment(line, "total")
                
                m = re.findall(fragment, clean_line)
                if m == []:
                    continue
                else:
                    instances.append((x, y))
            else:
                fragment = clean_fragment(fragment, "tags")
                clean_line = clean_fragment(line, "tags")

                if fragment not in clean_line:
                    continue
                else:
                    instances.append((x, y))

    return instances

# mode: "total" = clean completely, tags = remove tags and fix punc, punc = just fix punctuation.
def clean_fragment(line, mode):
    if mode != "punc":
        string = re.sub("[<][^<>]+[>]", "", line)
        string = re.sub("\n", "", string)
    else:
        string = line

    # TODO Add substitutions for stuff we want to streamline for checking purposes: e.g. "", '', etc? Look through a book to see.
    string = re.sub("“", "\"", string)
    string = re.sub("”", "\"", string)
    string = re.sub("‘", "\'", string)
    string = re.sub("’", "\'", string)
    string = string.replace(u'\xa0', u' ')

    string_parts = string.split(" ")
    non_empty = []
    for part in string_parts:
        if part != "":
            non_empty.append(part)

    string = " ".join(non_empty)


    if mode == "total":
        # Send to lower.
        string = string.lower()

        # Use re.findall() to split into tokens of just [A-Za-z0-9], stripping out punctuation.
        tokens = []
        for letter in string:
            if letter.isalnum() or letter == " ":
                tokens.append(letter)

        string = "".join(tokens)
        string = string.strip()
        words = string.split(" ")


        # String back together. ;)
        string = " ".join(words)
        string = re.sub("[ ]+", " ", string)


    return string


# Swap unwanted regex1 for equivalent regex2.
def substitute(line, regex1, regex2):
    return re.sub(regex1, regex2, line)

if __name__ == "__main__":
    thief = epub.read_epub(title)
    htmls = thief.get_items_of_type(ebooklib.ITEM_DOCUMENT)
    arrays = make_book_array(htmls)

    fragment = "why I was too lazy to study for spelling tests"
    lookup_fragments(arrays, fragment)

