#!/usr/bin/env python3
"""
Integration tests using synthetic epubs (no copyrighted content).
Covers: make_book_array, prepare_ebooks, set_metadata, do_book_binding,
        determine_chapter, do_ellipses, copy_chapter, process_chapters.
"""

import os

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import pytest

import book_functions as bf
import ellipsis as el
import search as sr
from conftest import BOOK_CHAPTERS, BOOK_TITLE, BOOK_AUTHOR, FIC_TITLE, FIC_AUTHOR, FIC_QUOTES


# ===========================================================================
# search.make_book_array
# ===========================================================================

class TestMakeBookArray:
    def test_returns_book_arrays(self, book_arrays):
        from search import BookArrays
        assert isinstance(book_arrays, BookArrays)
        assert all(isinstance(ch, list) for ch in book_arrays)

    def test_contains_expected_content_chapters(self, book_arrays):
        # At least as many chapters as we defined (nav may add one more)
        assert len(book_arrays) >= len(BOOK_CHAPTERS)

    def test_first_chapter_first_paragraph(self, book_arrays, book_chapter_index):
        assert book_arrays[book_chapter_index][0] == BOOK_CHAPTERS[0][1][0]

    def test_paragraph_counts_match(self, book_arrays, book_chapter_index):
        for offset, (_, paras) in enumerate(BOOK_CHAPTERS):
            assert len(book_arrays[book_chapter_index + offset]) == len(paras)

    def test_paragraphs_are_plain_text(self, book_arrays, book_chapter_index):
        for para in book_arrays[book_chapter_index]:
            assert "<" not in para


# ===========================================================================
# book_functions.prepare_ebooks  /  set_metadata
# ===========================================================================

class TestPrepareEbooks:
    def test_returns_three_values(self, fic_epub_path, book_epub_path):
        output, fic_htmls, arrays = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert output is not None
        assert fic_htmls is not None
        from search import BookArrays
        assert isinstance(arrays, BookArrays)

    def test_output_is_epub_book(self, fic_epub_path, book_epub_path):
        output, _, _ = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert isinstance(output, epub.EpubBook)

    def test_metadata_title_copied_from_fic(self, fic_epub_path, book_epub_path):
        output, _, _ = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert output.get_metadata("DC", "title")[0][0] == FIC_TITLE

    def test_metadata_author_copied_from_fic(self, fic_epub_path, book_epub_path):
        output, _, _ = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert output.get_metadata("DC", "creator")[0][0] == FIC_AUTHOR

    def test_arrays_contain_book_content(self, fic_epub_path, book_epub_path, book_chapter_index):
        _, _, arrays = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert arrays[book_chapter_index][0] == BOOK_CHAPTERS[0][1][0]

    def test_fic_htmls_excludes_nav_items(self, fic_epub_path, book_epub_path):
        _, fic_htmls, _ = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        assert not any(isinstance(item, epub.EpubNav) for item in fic_htmls)


# ===========================================================================
# book_functions.do_book_binding
# ===========================================================================

class TestDoBookBinding:
    def _make_output(self, fic_epub_path, book_epub_path):
        output, fic_htmls, _ = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        items = list(fic_htmls)
        toc, spine = [], ["nav"]
        for item in items:
            output.add_item(item)
            toc.append(item)
            spine.append(item)
        return output, toc, spine

    def test_output_file_created(self, tmp_path, fic_epub_path, book_epub_path):
        output, toc, spine = self._make_output(fic_epub_path, book_epub_path)
        out_path = str(tmp_path / "out.epub")
        bf.do_book_binding(output, toc, spine, out_path)
        assert os.path.exists(out_path)

    def test_output_is_readable_epub(self, tmp_path, fic_epub_path, book_epub_path):
        output, toc, spine = self._make_output(fic_epub_path, book_epub_path)
        out_path = str(tmp_path / "out.epub")
        bf.do_book_binding(output, toc, spine, out_path)
        result = epub.read_epub(out_path)
        assert result.get_metadata("DC", "title")[0][0] == FIC_TITLE


# ===========================================================================
# ellipsis.determine_chapter
# ===========================================================================

class TestDetermineChapter:
    def test_reading_chapter_returns_correct_index(self, reading_item, book_arrays, book_chapter_index, args):
        text = reading_item.get_content().decode("utf-8")
        lines = bf.parse_xhtml(text)
        result = el.determine_chapter(args, lines, book_arrays)
        assert result == book_chapter_index

    def test_intro_chapter_returns_minus_one(self, intro_item, book_arrays, args):
        text = intro_item.get_content().decode("utf-8")
        lines = bf.parse_xhtml(text)
        result = el.determine_chapter(args, lines, book_arrays)
        assert result == -1


# ===========================================================================
# ellipsis.do_ellipses
# ===========================================================================

class TestDoEllipses:
    def test_expands_first_quote_to_book_text(self, reading_item, book_arrays, args):
        soup = BeautifulSoup(reading_item.get_content(), "html.parser")
        output = el.do_ellipses(args, reading_item, book_arrays, soup).decode("utf-8")
        # Strip bold tags before checking — the book sentence is present but the
        # middle word is wrapped in <b>...</b>.
        output_no_bold = output.replace("<b>", "").replace("</b>", "")
        assert BOOK_CHAPTERS[0][1][0] in output_no_bold

    def test_ellipsis_form_no_longer_present(self, reading_item, book_arrays, args):
        soup = BeautifulSoup(reading_item.get_content(), "html.parser")
        output = el.do_ellipses(args, reading_item, book_arrays, soup).decode("utf-8")
        # The raw ellipsis quote should be replaced
        first_start, first_end = FIC_QUOTES[0][0], FIC_QUOTES[0][1]
        assert f"{first_start}...{first_end}" not in output

    def test_non_ellipsis_content_preserved(self, intro_item, book_arrays, args):
        soup = BeautifulSoup(intro_item.get_content(), "html.parser")
        output = el.do_ellipses(args, intro_item, book_arrays, soup).decode("utf-8")
        assert "Everyone gathered in the great hall" in output

    def test_expanded_lines_wrapped_in_bold(self, reading_item, book_arrays, args):
        soup = BeautifulSoup(reading_item.get_content(), "html.parser")
        output = el.do_ellipses(args, reading_item, book_arrays, soup).decode("utf-8")
        assert "<b>" in output


# ===========================================================================
# ellipsis.copy_chapter
# ===========================================================================

class TestCopyChapter:
    def test_returns_epub_html(self, intro_item, book_arrays, args):
        chapter = el.copy_chapter(args, intro_item, book_arrays)
        assert isinstance(chapter, epub.EpubHtml)

    def test_chapter_title_extracted(self, intro_item, book_arrays, args):
        chapter = el.copy_chapter(args, intro_item, book_arrays)
        assert chapter.title == "Introduction"

    def test_reading_chapter_title(self, reading_item, book_arrays, args):
        chapter = el.copy_chapter(args, reading_item, book_arrays)
        assert chapter.title == "Reading Chapter One"

    def test_chapter_filename_preserved(self, intro_item, book_arrays, args):
        chapter = el.copy_chapter(args, intro_item, book_arrays)
        assert chapter.file_name == intro_item.get_name()


# ===========================================================================
# ellipsis.process_chapters
# ===========================================================================

class TestProcessChapters:
    def test_toc_length_matches_input(self, fic_epub_path, book_epub_path, args):
        output, fic_htmls, arrays = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        fic_list = list(fic_htmls)
        _, toc, _ = el.process_chapters(args, output, iter(fic_list), arrays)
        assert len(toc) == len(fic_list)

    def test_spine_has_nav_plus_chapters(self, fic_epub_path, book_epub_path, args):
        output, fic_htmls, arrays = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        fic_list = list(fic_htmls)
        _, _, spine = el.process_chapters(args, output, iter(fic_list), arrays)
        assert spine[0] == "nav"
        assert len(spine) == len(fic_list) + 1

    def test_returns_epub_book(self, fic_epub_path, book_epub_path, args):
        output, fic_htmls, arrays = bf.prepare_ebooks(str(fic_epub_path), str(book_epub_path))
        result, _, _ = el.process_chapters(args, output, fic_htmls, arrays)
        assert isinstance(result, epub.EpubBook)
