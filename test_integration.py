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


# ===========================================================================
# Embedded mode (-e): bold-marked quotes
# ===========================================================================

def _embedded(el_module, args, line, arrays, chapter, prev=None):
    return el_module.do_embedded_paragraph(args, line, arrays, chapter, prev, el_module.ELLIPSIS_REGEX)


class TestDoEmbeddedParagraph:
    def test_self_contained_gap_is_filled_and_bolded(self, embedded_args, book_arrays, book_chapter_index):
        expected = BOOK_CHAPTERS[0][1][0]
        line = '<p>"<b>The stone glowed with a faint blue light ... the very first time.</b>"</p>'
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{expected}</b>"']

    def test_fic_narration_outside_bold_stays_plain(self, embedded_args, book_arrays, book_chapter_index):
        expected = BOOK_CHAPTERS[0][1][1]
        line = ('<p>Marina read aloud, "<b>He had never seen anything so strange '
                '... the old familiar paths.</b>" Then she stopped.</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'Marina read aloud, "<b>{expected}</b>" Then she stopped.']

    def test_straddled_quote_is_restored_with_narration_threaded_back(
            self, embedded_args, book_arrays, book_chapter_index):
        head, tail = BOOK_CHAPTERS[0][1][2].split(" endless ", 1)
        tail = "endless " + tail
        line = ('<p>"<b>The valley stretched out before him ...</b>" Mara paused, glancing up. '
                '"<b>... in the cool morning air.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{head}</b>" Mara paused, glancing up. "<b>{tail}</b>"']

    def test_straddled_quote_recovers_the_omitted_text(self, embedded_args, book_arrays, book_chapter_index):
        # The point of the expansion: text the fic elided is present afterwards.
        line = ('<p>"<b>The valley stretched out before him ...</b>" Mara paused, glancing up. '
                '"<b>... in the cool morning air.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert "endless and utterly silent" in paragraphs[0]

    def test_straddle_marked_on_one_side_only(self, embedded_args, book_arrays, book_chapter_index):
        head, tail = BOOK_CHAPTERS[0][1][2].split(" endless ", 1)
        tail = "endless " + tail
        line = ('<p>"<b>The valley stretched out before him</b>" Mara paused. '
                '"<b>... in the cool morning air.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{head}</b>" Mara paused. "<b>{tail}</b>"']

    def test_two_separate_quotes_fill_independently(self, embedded_args, book_arrays, book_chapter_index):
        first = BOOK_CHAPTERS[0][1][4]
        second = BOOK_CHAPTERS[0][1][5]
        line = ('<p>"<b>Alex took a deep breath ... of the ancient wall.</b>" she read, then added, '
                '"<b>The light faded slowly ... like a dark tide rising.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{first}</b>" she read, then added, "<b>{second}</b>"']

    def test_quote_spanning_book_paragraphs_splits_the_fic_paragraph(
            self, embedded_args, book_arrays, book_chapter_index):
        line = ('<p>"<b>The stone glowed with a faint blue light '
                '... in the cool morning air.</b>" she read.</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert len(paragraphs) == 3
        assert paragraphs[0] == f'"<b>{BOOK_CHAPTERS[0][1][0]}</b>'
        assert paragraphs[1] == f'<b>{BOOK_CHAPTERS[0][1][1]}</b>'
        assert paragraphs[2] == f'<b>{BOOK_CHAPTERS[0][1][2]}</b>" she read.'

    def test_trailing_ellipsis_before_a_quote_mark_runs_to_paragraph_end(
            self, embedded_args, book_arrays, book_chapter_index):
        # The closing quote after the last ellipsis must not cut the passage short at
        # the last fragment, nor be tacked on after the restored text.
        line = ('<p><b>The stone glowed with a faint blue light ... '
                '"The valley stretched out before him ..."</b></p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f"<b>{text}</b>" for text in BOOK_CHAPTERS[0][1][0:3]]

    def test_reworded_start_leaves_the_quote_alone(self, embedded_args, book_arrays, book_chapter_index):
        # The finish is found, but the fic reworded the start; no guessing in -e mode.
        line = ('<p><b>The pebble shone with a pale green glow ... '
                'for the very first time.</b></p>')
        paragraphs, prev = _embedded(el, embedded_args, line, book_arrays, book_chapter_index, prev=[0, 1, 2])
        assert paragraphs is None
        assert prev == [0, 1, 2]

    def test_reworded_start_is_found_near_the_finish(self, embedded_args, book_arrays, book_chapter_index):
        # The fic changed the start's last word ("reached" → "stretched"), so no exact
        # lookup finds it; the fuzzy search does, and the book text after it follows.
        line = ('<p><b>The stone glowed with a faint blue light as Alex stretched ... '
                'against the rough surface of the ancient wall.</b></p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs[0] == ('<b>The stone glowed with a faint blue light as Alex stretched '
                                 'out to touch it for the very first time.</b>')
        assert paragraphs[1:] == [f"<b>{text}</b>" for text in BOOK_CHAPTERS[0][1][1:5]]

    def test_reworded_finish_is_found_after_the_start(self, embedded_args, book_arrays, book_chapter_index):
        # The fic changed the finish's opening words ("stretches", and a comma), so no
        # exact lookup, whole or shortened, finds it; the fuzzy search does, and every
        # paragraph in between is restored.
        line = ('<p><b>The stone glowed with a faint blue light ... '
                'The valley stretches out before him, endless and utterly silent in the cool morning air.</b></p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f"<b>{BOOK_CHAPTERS[0][1][0]}</b>", f"<b>{BOOK_CHAPTERS[0][1][1]}</b>",
                              "<b>The valley stretches out before him, endless and utterly silent "
                              "in the cool morning air.</b>"]

    def test_strong_tag_is_treated_as_bold(self, embedded_args, book_arrays, book_chapter_index):
        expected = BOOK_CHAPTERS[0][1][4]
        line = '<p>"<strong>Alex took a deep breath ... of the ancient wall.</strong>"</p>'
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{expected}</b>"']

    def test_line_without_bold_is_left_alone(self, embedded_args, book_arrays, book_chapter_index):
        line = "<p>She trailed off... and said nothing at all.</p>"
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs is None

    def test_bold_without_a_gap_is_left_alone(self, embedded_args, book_arrays, book_chapter_index):
        line = '<p>"<b>Marina arrived at the tower just before dawn</b>" she read.</p>'
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs is None

    def test_quote_absent_from_the_book_is_left_alone(self, embedded_args, book_arrays, book_chapter_index):
        line = '<p>"<b>This sentence is nowhere ... in the book at all.</b>" she said.</p>'
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs is None

    def test_prev_advances_across_a_straddled_line(self, embedded_args, book_arrays, book_chapter_index):
        line = ('<p>"<b>The valley stretched out before him ...</b>" Mara paused. '
                '"<b>... in the cool morning air.</b>"</p>')
        _, prev = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert prev is not None
        assert prev[0] == book_chapter_index

    def test_prev_is_untouched_when_nothing_matched(self, embedded_args, book_arrays, book_chapter_index):
        line = '<p>"<b>This sentence is nowhere ... in the book at all.</b>" she said.</p>'
        _, prev = _embedded(el, embedded_args, line, book_arrays, book_chapter_index, prev=[0, 1, 2])
        assert prev == [0, 1, 2]


class TestDetermineChapterEmbedded:
    def test_bold_quote_votes_for_its_chapter(self, embedded_args, book_arrays, book_chapter_index):
        line = '<p>"<b>The stone glowed with a faint blue light ... the very first time.</b>"</p>'
        chapters, _ = el.determine_chapter_embedded(
            embedded_args, line, book_arrays, {}, None, el.ELLIPSIS_REGEX)
        assert chapters.get(book_chapter_index) == 1

    def test_line_without_bold_casts_no_vote(self, embedded_args, book_arrays):
        line = "<p>She trailed off... and said nothing at all.</p>"
        chapters, _ = el.determine_chapter_embedded(
            embedded_args, line, book_arrays, {}, None, el.ELLIPSIS_REGEX)
        assert chapters == {}

    def test_full_chapter_determines_the_right_chapter(self, embedded_args, embedded_reading_item,
                                                       book_arrays, book_chapter_index):
        lines = bf.parse_xhtml(embedded_reading_item.get_content().decode("utf-8"))
        assert el.determine_chapter(embedded_args, lines, book_arrays) == book_chapter_index


class TestDoEllipsesEmbedded:
    def test_restores_book_text_across_a_whole_chapter(self, embedded_args, embedded_reading_item, book_arrays):
        result = el.do_ellipses(embedded_args, embedded_reading_item, book_arrays, None).decode("utf-8")
        # Every quote but the straddled one is restored as a contiguous run.
        for index, paragraph in enumerate(BOOK_CHAPTERS[0][1][:7]):
            if index == 4:
                continue
            assert paragraph in result

    def test_straddled_fixture_quote_is_restored_around_its_narration(
            self, embedded_args, embedded_reading_item, book_arrays):
        result = el.do_ellipses(embedded_args, embedded_reading_item, book_arrays, None).decode("utf-8")
        # The narration splits book line 4, so both sides appear either side of it.
        assert "Alex took a deep breath" in result
        assert "against the rough surface of the ancient wall." in result
        assert "and steadied himself" in result

    def test_narration_survives_outside_the_bold(self, embedded_args, embedded_reading_item, book_arrays):
        result = el.do_ellipses(embedded_args, embedded_reading_item, book_arrays, None).decode("utf-8")
        assert "she read aloud." in result
        assert "Mara paused, glancing up." in result

    def test_default_mode_is_unaffected_by_the_flag(self, args, reading_item, book_arrays):
        # The default path must behave exactly as it did before -e existed.
        result = el.do_ellipses(args, reading_item, book_arrays, None).decode("utf-8")
        assert BOOK_CHAPTERS[0][1][0] in result


class TestEmbeddedNarrationPlacement:
    def test_narration_stays_with_its_own_quote(self, embedded_args, book_arrays, book_chapter_index):
        # A straddled quote followed by a second, separate quote: the narration
        # that interrupted the first must not drift past the second.
        head, tail = BOOK_CHAPTERS[0][1][0].split(" as Alex ", 1)
        tail = "as Alex " + tail
        second = BOOK_CHAPTERS[0][1][5]
        line = ('<p>"<b>The stone glowed with a faint blue light ...</b>" Mara paused. '
                '"<b>... the very first time.</b>" Then Jesse took over. '
                '"<b>The light faded slowly ... like a dark tide rising.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [
            f'"<b>{head}</b>" Mara paused. "<b>{tail}</b>" Then Jesse took over. "<b>{second}</b>"'
        ]

    def test_narration_sits_ahead_of_following_fic_text(self, embedded_args, book_arrays, book_chapter_index):
        head, tail = BOOK_CHAPTERS[0][1][2].split(" endless ", 1)
        tail = "endless " + tail
        line = ('<p>"<b>The valley stretched out before him ...</b>" Mara paused. '
                '"<b>... in the cool morning air.</b>" She looked away.</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [f'"<b>{head}</b>" Mara paused. "<b>{tail}</b>" She looked away.']

    def test_three_spans_thread_narration_back_into_the_passage(
            self, embedded_args, book_arrays, book_chapter_index):
        # Two interruptions: the first is threaded back in where the fic broke off
        # (using the fic's own quote marks), the last follows the passage.
        # Both interruptions are threaded back at their own points, the same rule
        # a two-span group follows.
        line = ('<p>"<b>The stone glowed with a faint blue light ...</b>" Mara paused. '
                '"<b>... as Alex reached out ...</b>" Jesse leaned in. '
                '"<b>... the very first time.</b>"</p>')
        paragraphs, _ = _embedded(el, embedded_args, line, book_arrays, book_chapter_index)
        assert paragraphs == [
            '"<b>The stone glowed with a faint blue light</b>" Mara paused. '
            '"<b>as Alex reached out</b>" Jesse leaned in. '
            '"<b>to touch it for the very first time.</b>"'
        ]
