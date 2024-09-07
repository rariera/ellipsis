#!/usr/bin/env python3

import pytest
import ebooklib
from ebooklib import epub

from ellipsis import get_fragments
from search import lookup_fragments
from book_functions import make_book_array

arrays_title = "testdata/tlt.epub"
regex = "[ ]?[\\[]?([.][.][.]+|…)[\\]]?[ ]?"

"""
Tests to write:
    - the rest of the basic tests, just grab four more normals.
    - Shorts - so some of the ones with just two or three words - 
    - Multiple ellipsis ones.
    - Multi-line ones (by which I mean ones that span multiple arrays positions).
    - Ones that are currently failing/not being found.
    - [later] Ones where the text isn't quite right? (so with words the wrong way round etc.)


"""


def test_lookup_basic_1():
    arrays = make_arrays(arrays_title)

    sentence = "I was used to the occasional weird experience...was more than I could handle."
    tokens = get_fragments(sentence, regex)

    instances_0 = lookup_fragments(tokens[0], arrays)
    instances_1 = lookup_fragments(tokens[1], arrays)

    assert (16, 1) in instances_0
    assert (16, 1) in instances_1

    #show_options(arrays, instances_0, instances_1)






def show_options(arrays, instances_0, instances_1):
    assert len(instances_0) > 0
    for instance in instances_0:
        print(f"{instance}: {arrays[instance[0]][instance[1]]}")

    assert len(instances_1) > 0
    for instance in instances_1:
        print(f"{instance}: {arrays[instance[0]][instance[1]]}")


def make_arrays(title):
    arrays_epub = epub.read_epub(arrays_title)

    array_htmls = arrays_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)

    arrays = make_book_array(array_htmls)

    return arrays

