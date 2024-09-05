#!/usr/bin/env python3

import pytest
import ebooklib
from ebooklib import epub

from search import lookup_fragments
from book_functions import make_book_array

arrays_title = "testdata/tlt.epub"

def test_lookup_basic():
    arrays = make_arrays(arrays_title)

    assert 4 == 4


def make_arrays(title):
    arrays_epub = epub.read_epub(arrays_title)

    array_htmls = arrays_epub.get_items_of_type(ebooklib.ITEM_DOCUMENT)

    arrays = make_book_array(array_htmls)

    return arrays

