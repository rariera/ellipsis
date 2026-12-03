#!/usr/bin/env python3
"""Unit tests for ellipsis.py, book_functions.py, and search.py."""

import argparse
import pytest

import ellipsis as el
import book_functions as bf
import search as sr

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_args(verbose=False, punctuation=False, embedded=False):
    return argparse.Namespace(verbose=verbose, punctuation=punctuation, embedded=embedded)


# ===========================================================================
# Section 1: pure utility functions in ellipsis.py
# ===========================================================================

class TestContainsAlnum:
    def test_alphanumeric_string(self):
        assert el.contains_alnum("hello") is True

    def test_mixed_string(self):
        assert el.contains_alnum("!a!") is True

    def test_digits_only(self):
        assert el.contains_alnum("123") is True

    def test_punctuation_only(self):
        assert el.contains_alnum("...!?") is False

    def test_empty_string(self):
        assert el.contains_alnum("") is False

    def test_spaces_only(self):
        assert el.contains_alnum("   ") is False


class TestAddToKey:
    def test_new_key(self):
        result = el.add_to_key({}, "a")
        assert result["a"] == 1

    def test_existing_key(self):
        result = el.add_to_key({"a": 3}, "a")
        assert result["a"] == 4

    def test_other_keys_untouched(self):
        result = el.add_to_key({"a": 1, "b": 2}, "a")
        assert result["b"] == 2


class TestGetBiggestKey:
    def test_empty_dict_returns_minus_one(self):
        assert el.get_biggest_key({}) == -1

    def test_value_below_threshold_returns_minus_one(self):
        assert el.get_biggest_key({"x": 4}) == -1

    def test_value_exactly_five_returns_key(self):
        assert el.get_biggest_key({"x": 5}) == "x"

    def test_value_above_five_returns_key(self):
        assert el.get_biggest_key({"x": 10}) == "x"

    def test_returns_key_with_highest_count(self):
        result = el.get_biggest_key({"a": 5, "b": 10, "c": 6})
        assert result == "b"

    def test_largest_key_below_threshold(self):
        assert el.get_biggest_key({"a": 3, "b": 2}) == -1


class TestNoInstances:
    def test_none_is_empty(self):
        assert el.no_instances(None) is True

    def test_empty_list_is_empty(self):
        assert el.no_instances([]) is True

    def test_non_empty_list_is_not_empty(self):
        assert el.no_instances([(0, 1)]) is False


class TestRebuildInstances:
    def test_single_option(self):
        assert el.rebuild_instances(2, [5]) == [(2, 5)]

    def test_multiple_options(self):
        assert el.rebuild_instances(1, [3, 7]) == [(1, 3), (1, 7)]

    def test_empty_options(self):
        assert el.rebuild_instances(0, []) == []


class TestGetLineNumbers:
    def test_extracts_second_element(self):
        instances = [(0, 3), (1, 7), (2, 0)]
        assert el.get_line_numbers(instances) == [3, 7, 0]

    def test_empty(self):
        assert el.get_line_numbers([]) == []


class TestListToString:
    def test_concatenates_lines(self):
        assert el.list_to_string(["<p>", "hello", "</p>"]) == "<p>hello</p>"

    def test_empty_list(self):
        assert el.list_to_string([]) == ""

    def test_single_element(self):
        assert el.list_to_string(["only"]) == "only"


class TestFindClosestNumber:
    def test_exact_match(self):
        assert el.find_closest_number(5, [3, 5, 8]) == 5

    def test_closest_above(self):
        assert el.find_closest_number(4, [2, 6, 10]) == 6

    def test_all_below_returns_none(self):
        assert el.find_closest_number(10, [1, 3, 5]) is None

    def test_empty_list_returns_none(self):
        assert el.find_closest_number(3, []) is None

    def test_single_option_above(self):
        assert el.find_closest_number(2, [9]) == 9

    def test_single_option_below(self):
        assert el.find_closest_number(5, [3]) is None


class TestFindChapterIndexes:
    def test_chapter_minus_one_returns_all(self):
        instances = [(0, 1), (1, 2), (2, 3)]
        assert el.find_chapter_indexes(instances, -1) == instances

    def test_filters_to_matching_chapter(self):
        instances = [(0, 1), (1, 2), (1, 5), (2, 3)]
        result = el.find_chapter_indexes(instances, 1)
        assert result == [(1, 2), (1, 5)]

    def test_no_matches_returns_empty(self):
        instances = [(0, 1), (0, 2)]
        assert el.find_chapter_indexes(instances, 3) == []

    def test_empty_instances(self):
        assert el.find_chapter_indexes([], 1) == []


class TestFindCommonChapters:
    def test_finds_shared_chapter(self):
        starts = [(0, 1), (1, 2)]
        finishes = [(1, 5), (2, 3)]
        good_starts, good_finishes = el.find_common_chapters(starts, finishes)
        assert (1, 2) in good_starts
        assert (1, 5) in good_finishes

    def test_no_common_chapter_returns_empty(self):
        starts = [(0, 1)]
        finishes = [(1, 5)]
        good_starts, good_finishes = el.find_common_chapters(starts, finishes)
        assert good_starts == []
        assert good_finishes == []

    def test_deduplicates_results(self):
        starts = [(0, 1), (0, 2)]
        finishes = [(0, 5), (0, 6)]
        good_starts, good_finishes = el.find_common_chapters(starts, finishes)
        assert len(good_starts) == len(set(good_starts))
        assert len(good_finishes) == len(set(good_finishes))

    def test_empty_inputs(self):
        assert el.find_common_chapters([], []) == ([], [])


# ===========================================================================
# Section 2: search.py — clean_fragment branches
# ===========================================================================

class TestCleanFragmentHyphens:
    def test_total_mode_turns_hyphens_into_spaces(self):
        assert sr.clean_fragment(make_args(), "Half-Blood Hill", ["total"]) == "half blood hill"

    def test_hyphens_mode_keeps_other_punctuation(self):
        assert sr.clean_fragment(make_args(), "Half-Blood, Hill.", ["tags", "hyphens"]) == "Half Blood, Hill."

    def test_punc_mode_keeps_hyphens(self):
        # punc text is output, or split into words aligned with book words.
        assert sr.clean_fragment(make_args(), "Half-Blood Hill", ["punc", "tags"]) == "Half-Blood Hill"


class TestQuoteStyle:
    def test_straight_fic_straightens_both_kinds(self):
        assert sr.quote_style(['"Hi," she said. "It\'s me."', "Don't."]) == (True, True)

    def test_curly_fic_is_left_alone(self):
        assert sr.quote_style(["“Hi,” she said. “It’s me.”"]) == (False, False)

    def test_kinds_are_judged_separately(self):
        assert sr.quote_style(['"It’s me," she said.']) == (True, False)

    def test_a_fic_with_no_marks_is_left_alone(self):
        assert sr.quote_style(["No quotes here."]) == (False, False)

    def test_a_few_curly_marks_are_tolerated(self):
        texts = ['"a"'] * 20 + ["“b”"]   # 40 straight, 2 curly
        assert sr.quote_style(texts)[0] is True

    def test_straighten_quotes(self):
        text = "“It’s ‘odd’,” she said."
        assert sr.straighten_quotes(text, True, False) == '"It’s ‘odd’," she said.'
        assert sr.straighten_quotes(text, False, True) == "“It's 'odd',” she said."
        assert sr.straighten_quotes(text) == text

    def test_make_book_array_straightens_only_the_raw_text(self):
        class Item:
            def get_content(self):
                return "<p>“It’s here,” she said.</p>".encode()
        plain = sr.make_book_array([Item()])
        straight = sr.make_book_array([Item()], straighten=(True, True))
        assert straight[0][0] == '"It\'s here," she said.'
        assert plain[0][0] == "“It’s here,” she said."
        assert straight.total == plain.total and straight.tags == plain.tags


class TestCleanFragment:
    def test_removes_html_tags_with_tags_mode(self):
        args = make_args()
        result = sr.clean_fragment(args, "<p>Hello world</p>", ["tags"])
        assert "<p>" not in result
        assert "Hello world" in result

    def test_newline_becomes_a_space_with_tags_mode(self):
        # Some books break lines inside a paragraph: the words either side stay apart.
        args = make_args()
        assert sr.clean_fragment(args, "Hello\nworld", ["tags"]) == "Hello world"

    def test_curly_double_quotes_replaced(self):
        args = make_args()
        result = sr.clean_fragment(args, "“hello”", [])
        assert '"hello"' == result

    def test_curly_single_quotes_replaced(self):
        args = make_args()
        result = sr.clean_fragment(args, "‘it’s", [])
        assert "it's" in result

    def test_nbsp_replaced_with_space(self):
        args = make_args()
        result = sr.clean_fragment(args, "a\xa0b", [])
        assert result == "a b"

    def test_total_mode_lowercases(self):
        args = make_args()
        result = sr.clean_fragment(args, "Hello World", ["total"])
        assert result == "hello world"

    def test_total_mode_strips_punctuation(self):
        args = make_args()
        result = sr.clean_fragment(args, "Hello, World!", ["total"])
        assert "," not in result
        assert "!" not in result

    def test_case_mode_preserves_case(self):
        args = make_args()
        result = sr.clean_fragment(args, "Hello World", ["case"])
        assert "H" in result

    def test_case_mode_preserves_common_punctuation(self):
        # "case" means preserve case; only "total" strips ,.?! — so commas ARE kept
        args = make_args()
        result = sr.clean_fragment(args, "Hello, World!", ["case"])
        assert "," in result
        assert "H" in result  # case is preserved

    def test_punc_mode_keeps_punctuation(self):
        args = make_args()
        result = sr.clean_fragment(args, "Hello, World!", ["punc"])
        assert "," in result
        assert "!" in result

    def test_punctuation_flag_keeps_common_punc_without_total_mode(self):
        # punctuation flag enters the strip loop but "total" is not in modelist,
        # so ,.?! are still appended — only non-standard punctuation is stripped
        args = make_args(punctuation=True)
        result = sr.clean_fragment(args, "Hello, World!", ["tags"])
        assert "," in result

    def test_punctuation_flag_does_not_strip_when_punc_in_modelist(self):
        args = make_args(punctuation=True)
        result = sr.clean_fragment(args, "Hello, World!", ["punc"])
        assert "," in result

    def test_strips_leading_trailing_whitespace(self):
        args = make_args()
        result = sr.clean_fragment(args, "  hello  ", [])
        assert result == "hello"

    def test_collapses_extra_spaces(self):
        args = make_args()
        result = sr.clean_fragment(args, "hello   world", [])
        assert result == "hello world"

    def test_empty_parts_removed(self):
        args = make_args()
        result = sr.clean_fragment(args, "a  b", [])
        assert "  " not in result


# ===========================================================================
# Section 3: book_functions.py — tag-parsing utilities
# ===========================================================================

class TestGetTagType:
    def test_opening_tag(self):
        assert bf.get_tag_type("p class=\"foo\"") == bf.OPENING

    def test_closing_tag(self):
        assert bf.get_tag_type("/p") == bf.CLOSING

    def test_complete_tag(self):
        assert bf.get_tag_type("br/") == bf.COMPLETE

    def test_comment_is_complete(self):
        assert bf.get_tag_type("!--chapter content--") == bf.COMPLETE

    def test_closing_style_comment_is_complete(self):
        assert bf.get_tag_type("!--/chapter content--") == bf.COMPLETE


class TestGetInnards:
    def test_opening_innards(self):
        # <p class="x"> → innards = 'p class="x"'
        text = '<p class="x">'
        result = bf.get_innards(text, bf.OPENING, 0, len(text) - 1)
        assert result == 'p class="x"'

    def test_closing_innards(self):
        # </p> → innards = 'p'
        text = "</p>"
        result = bf.get_innards(text, bf.CLOSING, 0, len(text) - 1)
        assert result == "p"

    def test_complete_innards(self):
        # <br/> → innards = 'br'
        text = "<br/>"
        result = bf.get_innards(text, bf.COMPLETE, 0, len(text) - 1)
        assert result == "br"


class TestMakeLine:
    def test_extracts_slice(self):
        text = "abc<p>def</p>ghi"
        # start=3, finish=6  → '<p>d'  ... wait, finish is index of ">", so finish+1
        assert bf.make_line(text, 3, 5) == "<p>"

    def test_full_tag(self):
        text = "<html>"
        assert bf.make_line(text, 0, 5) == "<html>"


class TestGetTagAction:
    def test_p_tag(self):
        assert bf.get_tag_action("<p>") == "p"

    def test_p_class_tag(self):
        assert bf.get_tag_action('<p class="foo">') == "p"

    def test_closing_tag(self):
        assert bf.get_tag_action("</p>") == "p"

    def test_div_tag(self):
        assert bf.get_tag_action("<div>") == "div"

    def test_h2_tag(self):
        assert bf.get_tag_action("<h2>") == "h2"


class TestParseXhtml:
    def test_single_paragraph(self):
        text = "<p>Hello world</p>"
        lines = bf.parse_xhtml(text)
        assert "<p>Hello world</p>" in lines

    def test_multiple_paragraphs(self):
        text = "<p>First</p><p>Second</p>"
        lines = bf.parse_xhtml(text)
        assert any("First" in l for l in lines)
        assert any("Second" in l for l in lines)

    def test_nested_tag_is_single_line(self):
        text = "<p><em>italic</em></p>"
        lines = bf.parse_xhtml(text)
        # The whole <p>…</p> block should be one line
        assert any("italic" in l for l in lines)

    def test_complete_tag_is_own_line(self):
        text = "<br/>"
        lines = bf.parse_xhtml(text)
        assert "<br/>" in lines

    def test_empty_string(self):
        lines = bf.parse_xhtml("")
        assert lines == []

    def test_comment_does_not_swallow_following_content(self):
        # AO3 chapter files wrap the chapter text in comments like these.
        text = ('<!--chapter content-->\n<div class="userstuff1">\n'
                '<p>First</p>\n<p>Second</p>\n</div>\n<!--/chapter content-->\n'
                '<p>End notes</p>')
        lines = bf.parse_xhtml(text)
        assert "<p>First</p>" in lines
        assert "<p>Second</p>" in lines
        assert "<p>End notes</p>" in lines

    def test_comment_inside_paragraph_stays_in_line(self):
        text = "<p>Before<!-- note -->after</p>"
        lines = bf.parse_xhtml(text)
        assert lines == ["<p>Before<!-- note -->after</p>"]


# ===========================================================================
# Section 4: ellipsis.py — get_fragments branches
# ===========================================================================

ELLIPSIS_REGEX = r"[ ]?[\[]?([.][.][.]+|…+|([.] )([.] )([.] )+)[\]]?[ ]?"

class TestGetFragments:
    def test_splits_on_ellipsis_dots(self):
        args = make_args()
        tokens = el.get_fragments(args, "start fragment...end fragment", ELLIPSIS_REGEX)
        assert len(tokens) == 2
        assert tokens[0] != ""
        assert tokens[1] != ""

    def test_splits_on_unicode_ellipsis(self):
        args = make_args()
        tokens = el.get_fragments(args, "before…after words here", ELLIPSIS_REGEX)
        assert len(tokens) == 2

    def test_single_word_fragment_becomes_empty(self):
        args = make_args()
        tokens = el.get_fragments(args, "word...two words here", ELLIPSIS_REGEX)
        assert tokens[0] == ""
        assert tokens[1] != ""

    def test_returns_all_fragments_when_more_than_two(self):
        args = make_args()
        tokens = el.get_fragments(args, "alpha beta...middle words...gamma delta", ELLIPSIS_REGEX)
        assert len(tokens) == 3

    def test_non_alnum_only_token_is_skipped(self):
        args = make_args()
        tokens = el.get_fragments(args, "real words here...end result here", ELLIPSIS_REGEX)
        assert len(tokens) == 2

    def test_trailing_punctuation_only_piece_is_an_open_edge(self):
        # 'Dirty rotten ..."' — the closing quote mark means the quote runs on,
        # exactly as a bare trailing ellipsis would.
        args = make_args()
        tokens = el.get_fragments(args, 'He pushed me hard ... "Quest ... dirty rotten ..."', ELLIPSIS_REGEX)
        assert tokens[-1] == ""
        assert tokens[-2] != ""

    def test_leading_punctuation_only_piece_is_an_open_edge(self):
        args = make_args()
        tokens = el.get_fragments(args, '"... got to make a plan', ELLIPSIS_REGEX)
        assert tokens[0] == ""

    def test_interior_punctuation_only_piece_is_still_skipped(self):
        args = make_args()
        tokens = el.get_fragments(args, 'alpha beta gamma ... " ... delta epsilon', ELLIPSIS_REGEX)
        assert len(tokens) == 2

    def test_empty_sentence_returns_empty_tokens(self):
        args = make_args()
        tokens = el.get_fragments(args, "...", ELLIPSIS_REGEX)
        # Both sides have no content
        assert all(t == "" for t in tokens)


class TestFicEdges:
    def test_keeps_the_text_either_side(self):
        assert el.fic_edges("alpha beta ... gamma delta", ELLIPSIS_REGEX) == ("alpha beta", "gamma delta")

    def test_punctuation_only_edges_are_dropped(self):
        assert el.fic_edges('"... alpha beta ..."', ELLIPSIS_REGEX) == ("", "")

    def test_no_ellipsis_has_no_post(self):
        assert el.fic_edges("alpha beta", ELLIPSIS_REGEX) == ("alpha beta", "")


class TestEmbeddedOneWordFragments:
    def test_embedded_mode_keeps_one_word_pieces(self):
        tokens = el.get_fragments(make_args(embedded=True), "Quest ... dirty rotten", ELLIPSIS_REGEX)
        assert tokens == ["Quest", "dirty rotten"]

    def test_default_mode_still_blanks_one_word_pieces(self):
        tokens = el.get_fragments(make_args(), "Quest ... dirty rotten", ELLIPSIS_REGEX)
        assert tokens == ["", "dirty rotten"]

    def test_unique_word_is_kept(self):
        tokens, instances = el.drop_ambiguous_words(["Quest", "a b"], [[(0, 3)], [(0, 5)]], 0)
        assert tokens == ["Quest", "a b"]
        assert instances == [[(0, 3)], [(0, 5)]]

    def test_repeated_word_becomes_an_open_edge(self):
        tokens, instances = el.drop_ambiguous_words(["Quest", "a b"], [[(0, 3), (0, 9)], [(0, 5)]], 0)
        assert tokens == ["", "a b"]
        assert instances == [[], [(0, 5)]]

    def test_uniqueness_is_judged_within_the_chapter(self):
        tokens, instances = el.drop_ambiguous_words(["Quest"], [[(0, 3), (1, 9)]], 1)
        assert tokens == ["Quest"]
        assert instances == [[(1, 9)]]

    def test_without_a_chapter_word_must_be_unique_overall(self):
        tokens, _ = el.drop_ambiguous_words(["Quest"], [[(0, 3), (1, 9)]], -1)
        assert tokens == [""]

    def test_multi_word_fragments_are_untouched(self):
        tokens, instances = el.drop_ambiguous_words(["a b"], [[(0, 1), (0, 2)]], 0)
        assert tokens == ["a b"]
        assert instances == [[(0, 1), (0, 2)]]


class TestIsConfidentSpan:
    def test_embedded_trusts_a_short_fragment_that_is_unique(self):
        args = make_args(embedded=True)
        assert el.is_confident_span(args, ("July passed.", "a b"), ([(0, 1)], [(0, 20)]), (0, 1), (0, 20))

    def test_default_mode_still_needs_three_words(self):
        args = make_args()
        assert not el.is_confident_span(args, ("July passed.", "a b c"), ([(0, 1)], [(0, 20)]), (0, 1), (0, 20))

    def test_embedded_still_trusts_a_long_fragment_that_repeats(self):
        args = make_args(embedded=True)
        anchors = ("To fight the Minotaur", "You talk in your sleep")
        assert el.is_confident_span(args, anchors, ([(0, 1), (0, 30)], [(0, 13)]), (0, 1), (0, 13))

    def test_embedded_refuses_a_short_fragment_that_repeats(self):
        args = make_args(embedded=True)
        assert not el.is_confident_span(args, ("Keep walking.", "a b c"),
                                        ([(0, 1), (0, 30)], [(0, 13)]), (0, 1), (0, 13))

    def test_a_missing_end_is_never_confident(self):
        args = make_args(embedded=True)
        assert not el.is_confident_span(args, ("a", "b"), ([], [(0, 20)]), None, (0, 20))


class TestWordCount:
    def test_only_words_with_letters_or_digits_count(self):
        assert el.word_count('But - "') == 1

    def test_one_real_word_is_blanked_in_default_mode(self):
        tokens = el.get_fragments(make_args(), 'But - " ... he reeked like meat', ELLIPSIS_REGEX)
        assert tokens[0] == ""

    def test_one_real_word_with_punctuation_is_judged_by_uniqueness(self):
        tokens, _ = el.drop_ambiguous_words(['But - "'], [[(0, 1), (0, 2)]], 0)
        assert tokens == [""]


class TestFuzzyStart:
    def test_score_is_high_for_a_close_rewording(self):
        frag = "she cackled savouring the idea".split()
        line = "she cackled savoring the idea then she and her sisters rose".split()
        score, first, last, head, tail = el.fuzzy_score(frag, line)
        assert score > 0.6 and (first, last, head, tail) == (0, 4, 0, 0)

    def test_scattered_matches_score_low(self):
        frag = "the cat sat on the mat".split()
        line = ("the dog ran far away and then sat down by a fire on cold nights "
                "while the rain fell on the old mat").split()
        assert el.fuzzy_score(frag, line)[0] < el.FUZZY_MIN_SCORE

    def test_tail_counts_the_fics_unmatched_last_words(self):
        _, _, last, _, tail = el.fuzzy_score("how does he do that i marvelled".split(),
                                          "how does he do that i marveled".split())
        assert (last, tail) == (5, 1)

    def test_extend_over_tail_to_the_books_clause_end(self):
        pieces, _ = el.split_pieces("crushed, fried, and hosed down all at the same time. Then")
        # matched up to "at" (index 6); the fic's "once." was left over
        assert el.extend_over_tail(pieces, 6, 1, "hosed down all at once.") == 9

    def test_extend_over_tail_by_word_count_without_punctuation(self):
        pieces, _ = el.split_pieces("as Alex reached out to touch it")
        assert el.extend_over_tail(pieces, 1, 1, "as Alex stretched") == 2

    def test_no_tail_leaves_the_end_alone(self):
        assert el.extend_over_tail(["a", "b", "c"], 1, 0, "a b") == 1

    def _arrays(self):
        return [["Some unrelated opening words here.",
                 "She cackled, savoring the idea. Then she and her sisters rose on their wings.",
                 "Middle paragraph of the story.",
                 "I was tired and sore and drained."]]

    def test_finds_a_reworded_start_before_the_finish(self):
        found = el.find_fuzzy_start(make_args(embedded=True), self._arrays(),
                                    "She cackled, savouring the idea.", [(0, 3)], 0, None)
        assert found == ((0, 1), (0, 3), "She cackled, savoring the idea.")

    def test_refuses_a_start_too_short_to_trust(self):
        found = el.find_fuzzy_start(make_args(embedded=True), self._arrays(),
                                    "She cackled.", [(0, 3)], 0, None)
        assert found is None

    def test_refuses_a_weak_match(self):
        found = el.find_fuzzy_start(make_args(embedded=True), self._arrays(),
                                    "Nothing in this book looks like these words.", [(0, 3)], 0, None)
        assert found is None

    def test_does_not_look_before_prev(self):
        found = el.find_fuzzy_start(make_args(embedded=True), self._arrays(),
                                    "She cackled, savouring the idea.", [(0, 3)], 0, [0, 2, 0])
        assert found is None

    def test_refuses_a_match_squeezed_into_too_few_words(self):
        # 7 of the fic's 10 words match in a row: strong enough to score, but the book
        # text is only 0.7 times as long as the fic's start.
        arrays = [["Opening words.", "one two three four five six seven", "The finish line."]]
        start = "one two three four five six seven eight nine ten"
        assert el.fuzzy_score(start.split(), arrays[0][1].split())[0] >= el.FUZZY_MIN_SCORE
        assert el.find_fuzzy_start(make_args(), arrays, start, [(0, 2)], 0, None) is None

    def test_searches_prevs_paragraph_only_after_prev(self):
        arrays = [["The previous quote ends here. She cackled, savoring the idea.", "I was tired."]]
        found = el.find_fuzzy_start(make_args(), arrays, "She cackled, savouring the idea.", [(0, 1)], 0, [0, 0, 4])
        assert found == ((0, 0), (0, 1), "She cackled, savoring the idea.")

    def test_never_starts_before_prev_in_its_paragraph(self):
        arrays = [["She cackled, savoring the idea. The previous quote ends here.", "I was tired."]]
        found = el.find_fuzzy_start(make_args(), arrays, "She cackled, savouring the idea.", [(0, 1)], 0, [0, 0, 9])
        assert found is None

    def test_apply_swaps_in_the_books_wording_and_pins_both_ends(self):
        tokens = ["She cackled, savouring the idea.", "tired and sore"]
        result = el.apply_fuzzy_start(make_args(), self._arrays(), tokens, [[], [(0, 3)]], 0, None)
        assert result == (["She cackled, savoring the idea.", "tired and sore"], [[(0, 1)], [(0, 3)]], False)

    def test_apply_searches_when_the_start_was_only_found_in_another_chapter(self):
        # A shortened start matched in chapter 1; this quote is in chapter 0.
        arrays = self._arrays() + [["what he said is here"]]
        tokens = ["She cackled, savouring the idea.", "tired and sore"]
        result = el.apply_fuzzy_start(make_args(), arrays, tokens, [[(1, 0)], [(0, 3)]], 0, None)
        assert result == (["She cackled, savoring the idea.", "tired and sore"], [[(0, 1)], [(0, 3)]], False)

    def test_apply_searches_with_the_fics_own_wording(self):
        # get_instances left only a shortened start ("the idea."); the fic's whole start is searched for.
        tokens, originals = ["the idea.", "tired and sore"], ["She cackled, savouring the idea.", "tired and sore"]
        result = el.apply_fuzzy_start(make_args(), self._arrays(), tokens, [[(1, 0)], [(0, 3)]], 0, None, originals)
        assert result[0][0] == "She cackled, savoring the idea." and result[1][0] == [(0, 1)]

    def test_apply_leaves_a_found_start_alone(self):
        tokens, instances = ["She cackled, savoring", "tired and sore"], [[(0, 1)], [(0, 3)]]
        assert el.apply_fuzzy_start(make_args(), self._arrays(), tokens, instances, 0, None) == (tokens, instances, False)

    def test_apply_leaves_an_open_start_alone(self):
        tokens, instances = ["", "tired and sore"], [[], [(0, 3)]]
        assert el.apply_fuzzy_start(make_args(), self._arrays(), tokens, instances, 0, None) == (tokens, instances, False)

    def test_apply_reports_a_start_it_cannot_find(self):
        tokens, instances = ["Nothing in this book looks like these words.", "tired and sore"], [[], [(0, 3)]]
        assert el.apply_fuzzy_start(make_args(), self._arrays(), tokens, instances, 0, None) == (tokens, instances, True)

    def test_apply_reports_a_missing_start_when_the_finish_is_missing_too(self):
        tokens, instances = ["She cackled, savouring the idea.", "a b c"], [[], []]
        assert el.apply_fuzzy_start(make_args(), self._arrays(), tokens, instances, 0, None) == (tokens, instances, True)


class TestFuzzyFinish:
    def _arrays(self):
        return [["Opening words of the story.",
                 "She cackled, savoring the idea. Then she and her sisters rose on their wings.",
                 "Middle paragraph of the story.",
                 "From what I’d seen, Dionysus’s kids were actually good athletes, but only two.",
                 "Closing words."]]

    def test_a_stray_early_match_does_not_stretch_the_score(self):
        frag = "underground always smells like monsters".split()
        line = "underground he said distastefully underground air always smells like monsters".split()
        score, first, last, head, tail = el.fuzzy_score(frag, line)
        assert (first, last, head, tail) == (6, 9, 1, 0)
        assert score > 0.6

    def test_extend_over_head_to_the_books_clause_start(self):
        pieces, _ = el.split_pieces("From what I’d seen, Dionysus’s kids were actually good")
        # matched from "kids" (index 5); the fic's "Dionysus'" was left over
        assert el.extend_over_head(pieces, 5, 1, "Dionysus' kids were actually good") == 4

    def test_extend_over_head_by_word_count_mid_clause(self):
        pieces, _ = el.split_pieces("the one with the huge pine tree")
        assert el.extend_over_head(pieces, 3, 1, "was the huge pine tree") == 2

    def test_no_head_leaves_the_start_alone(self):
        assert el.extend_over_head(["a", "b", "c"], 1, 0, "b c") == 1

    def test_finds_a_reworded_finish_after_the_start(self):
        found = el.find_fuzzy_finish(make_args(), self._arrays(),
                                     "Dionysus' kids were actually good athletes", "She cackled,",
                                     [(0, 1)], 0)
        assert found == ((0, 1), (0, 3), "Dionysus’s kids were actually good athletes,")

    def test_searches_the_starts_paragraph_only_after_the_start(self):
        arrays = [["Then she and her sisters rose. She cackled, savoring the idea.", "Other words."]]
        found = el.find_fuzzy_finish(make_args(), arrays, "Then she and the sisters rose.", "She cackled,",
                                     [(0, 0)], 0)
        assert found is None

    def test_refuses_a_weak_match(self):
        found = el.find_fuzzy_finish(make_args(), self._arrays(), "Nothing in this book looks like these words.",
                                     "She cackled,", [(0, 1)], 0)
        assert found is None

    def test_apply_swaps_in_the_books_wording_and_pins_both_ends(self):
        tokens = ["She cackled,", "Dionysus' kids were actually good athletes"]
        result = el.apply_fuzzy_finish(make_args(), self._arrays(), tokens, [[(0, 1), (0, 4)], []], 0)
        assert result == (["She cackled,", "Dionysus’s kids were actually good athletes,"], [[(0, 1)], [(0, 3)]])

    def test_apply_searches_when_the_finish_was_only_found_in_another_chapter(self):
        arrays = self._arrays() + [["kids were actually good"]]
        tokens = ["She cackled,", "Dionysus' kids were actually good athletes"]
        result = el.apply_fuzzy_finish(make_args(), arrays, tokens, [[(0, 1)], [(1, 0)]], 0)
        assert result == (["She cackled,", "Dionysus’s kids were actually good athletes,"], [[(0, 1)], [(0, 3)]])

    def test_apply_searches_for_the_finish_with_the_fics_own_wording(self):
        tokens = ["She cackled,", "kids were actually"]
        originals = ["She cackled,", "Dionysus' kids were actually good athletes"]
        result = el.apply_fuzzy_finish(make_args(), self._arrays(), tokens, [[(0, 1)], [(1, 0)]], 0, originals)
        assert result[0][1] == "Dionysus’s kids were actually good athletes,"

    def test_apply_leaves_a_found_finish_alone(self):
        tokens, instances = ["She cackled,", "Middle paragraph"], [[(0, 1)], [(0, 2)]]
        assert el.apply_fuzzy_finish(make_args(), self._arrays(), tokens, instances, 0) == (tokens, instances)

    def test_apply_needs_a_start(self):
        tokens, instances = ["", "Dionysus' kids were actually good athletes"], [[], []]
        assert el.apply_fuzzy_finish(make_args(), self._arrays(), tokens, instances, 0) == (tokens, instances)

    def test_apply_leaves_an_unfound_finish_as_it_was(self):
        tokens, instances = ["She cackled,", "Nothing in this book looks like these words."], [[(0, 1)], []]
        assert el.apply_fuzzy_finish(make_args(), self._arrays(), tokens, instances, 0) == (tokens, instances)


class TestOpenEdgeAnchors:
    def test_closed_edges_use_outer_fragments(self):
        assert el.open_edge_anchors(["a b", "c d", "e f"], [[1], [2], [3]]) == (0, 2)

    def test_open_edges_move_inward_to_found_fragments(self):
        assert el.open_edge_anchors(["", "", "c d", "e f", ""], [[], [], [1], [2], []]) == (2, 3)

    def test_open_edge_with_nothing_found_inward_stays_put(self):
        assert el.open_edge_anchors(["a b", "", ""], [[1], [], []]) == (0, 2)


# ===========================================================================
# Section 5: ellipsis.py — get_instances branches
# ===========================================================================

class TestGetInstances:
    """Tests for get_instances; uses a simple stub for lookup_fragments."""

    def _make_arrays(self):
        # Two chapters, two lines each
        return [["line one zero", "line one one"], ["line two zero", "line two one"]]

    def test_both_tokens_non_empty(self):
        args = make_args()
        arrays = self._make_arrays()
        instances, *_ = el.get_instances(args, ["line one", "line two"], arrays)
        assert isinstance(instances[0], list)
        assert isinstance(instances[-1], list)

    def test_first_token_empty(self):
        args = make_args()
        arrays = self._make_arrays()
        instances, *_ = el.get_instances(args, ["", "line two zero"], arrays)
        assert instances[0] == []
        assert len(instances[-1]) > 0

    def test_second_token_empty(self):
        args = make_args()
        arrays = self._make_arrays()
        instances, *_ = el.get_instances(args, ["line one zero", ""], arrays)
        assert instances[-1] == []
        assert len(instances[0]) > 0

    def test_both_tokens_empty(self):
        args = make_args()
        arrays = self._make_arrays()
        instances, *_ = el.get_instances(args, ["", ""], arrays)
        assert instances[0] == []
        assert instances[-1] == []

    def test_three_tokens_returns_three_lists(self):
        args = make_args()
        arrays = self._make_arrays()
        instances, *_ = el.get_instances(args, ["line one zero", "line one one", "line two zero"], arrays)
        assert len(instances) == 3
        assert isinstance(instances[1], list)

    def test_start_fragment_embedded_fallback_finds_match(self):
        # Full start token includes a non-book prefix; sub-fragment from the right matches.
        args = make_args()
        arrays = [["the quick brown fox ran"]]
        tokens = ["narrator said the quick brown fox ran", "brown fox ran"]
        instances, *_ = el.get_instances(args, tokens, arrays)
        assert len(instances[0]) > 0

    def test_start_fragment_embedded_fallback_updates_effective_token(self):
        # Effective token for the start fragment is updated to the sub-fragment so that
        # get_trim_parameters finds the exact start position in the book line.
        args = make_args()
        arrays = [["the quick brown fox ran"]]
        original = "narrator said the quick brown fox ran"
        instances, eff_tokens, *_ = el.get_instances(args, [original, "brown fox ran"], arrays)
        assert eff_tokens[0] != original
        assert "narrator" not in eff_tokens[0]

    def test_end_fragment_embedded_fallback_finds_match(self):
        # Full end token includes a non-book suffix; sub-fragment from the left matches.
        args = make_args()
        arrays = [["jumped over the fence"]]
        tokens = ["jumped over", "jumped over the fence narrator remarked"]
        instances, *_ = el.get_instances(args, tokens, arrays)
        assert len(instances[-1]) > 0

    def test_end_fragment_embedded_fallback_updates_effective_token(self):
        # Effective token for the end fragment is updated to the matched sub-fragment so
        # that get_end_start_pos can find the correct cut point in the book line.
        args = make_args()
        arrays = [["jumped over the fence"]]
        original = "jumped over the fence narrator remarked"
        instances, eff_tokens, *_ = el.get_instances(args, ["jumped over", original], arrays)
        assert eff_tokens[-1] != original
        assert "narrator" not in eff_tokens[-1]

    def test_embedded_fallback_no_match_returns_empty(self):
        # When even sub-fragments find nothing, instances remain empty.
        args = make_args()
        arrays = [["completely different content here"]]
        tokens = ["narrator said absolutely nothing relevant", "also nothing relevant here at all"]
        instances, *_ = el.get_instances(args, tokens, arrays)
        assert instances[0] == []
        assert instances[-1] == []

    def test_middle_fragment_no_fallback(self):
        # The embedded fallback only applies to first and last tokens, not middle ones.
        args = make_args()
        arrays = [["line one zero", "line one one", "line two zero"]]
        tokens = ["line one zero", "narrator said nothing", "line two zero"]
        instances, *_ = el.get_instances(args, tokens, arrays)
        assert instances[1] == []


# ===========================================================================
# Section 6: ellipsis.py — choose_instances and related helpers
# ===========================================================================

class TestChooseByProximity:
    def test_picks_closest_start_before_finish(self):
        starts = [(0, 2), (0, 8)]
        finishes = [(0, 5)]
        new_starts, new_finishes = el.choose_by_proximity(starts, finishes)
        assert new_starts == [(0, 2)]
        assert new_finishes == [(0, 5)]

    def test_when_all_starts_after_finish_uses_target(self):
        starts = [(0, 7), (0, 9)]
        finishes = [(0, 3)]
        new_starts, new_finishes = el.choose_by_proximity(starts, finishes)
        # closest is None → falls back to target
        assert new_starts == [(0, 3)]
        assert new_finishes == [(0, 3)]

    def test_empty_inputs_returned_unchanged(self):
        assert el.choose_by_proximity([], [(0, 1)]) == ([], [(0, 1)])
        assert el.choose_by_proximity([(0, 1)], []) == ([(0, 1)], [])

    def test_skips_a_finish_that_no_start_precedes(self):
        # The finish occurs early in the chapter too; pairing with that one would
        # invent a start at line 20, where the start was never found.
        assert el.choose_by_proximity([(20, 177)], [(20, 20), (20, 186)]) == ([(20, 177)], [(20, 186)])

    def test_keeps_the_first_finish_when_a_start_precedes_it(self):
        starts, finishes = [(0, 2), (0, 50)], [(0, 5), (0, 51)]
        assert el.choose_by_proximity(starts, finishes) == ([(0, 2)], [(0, 5)])


class TestBookEllipsis:
    BOOK = [["Opening line.", "“But . . .” Annabeth spoke. I could tell her mind was racing.",
             "But I said nothing. Annabeth spoke at last."]]

    def test_clean_ellipses_marks_every_style_alike(self):
        args = make_args()
        assert (sr.clean_ellipses(args, '"But..." Annabeth spoke.')
                == sr.clean_ellipses(args, "“But . . .” Annabeth spoke.")
                == sr.clean_ellipses(args, "But… Annabeth spoke")
                == f"but {sr.ELLIPSIS_MARK} annabeth spoke")

    def test_finds_a_line_whose_ellipsis_is_the_books(self):
        assert sr.find_book_ellipsis(make_args(), '"But..." Annabeth spoke.', self.BOOK) == (0, 1)

    def test_a_real_gap_is_not_a_book_ellipsis(self):
        # The words either side are adjacent in the book, but with no ellipsis there.
        assert sr.find_book_ellipsis(make_args(), "But I said nothing ... Annabeth spoke at last.", self.BOOK) is None

    def test_words_must_be_whole(self):
        assert sr.find_book_ellipsis(make_args(), '"ut..." Annabeth spoke.', self.BOOK) is None

    def test_an_ellipsis_alone_is_not_enough(self):
        assert sr.find_book_ellipsis(make_args(), "...", self.BOOK) is None

    def test_book_arrays_cache_their_ellipsis_lines(self):
        args = make_args()
        arrays = sr.BookArrays(self.BOOK, [[sr.clean_fragment(args, l, ["total"]) for l in self.BOOK[0]]],
                               [[sr.clean_fragment(args, l, ["tags"]) for l in self.BOOK[0]]])
        assert sr.find_book_ellipsis(args, '"But..." Annabeth spoke.', arrays) == (0, 1)
        assert arrays._ellipsis_lines is sr.book_ellipsis_lines(args, arrays)

    def test_embedded_quote_with_the_books_ellipsis_is_left_alone(self):
        line = '<p><b>"But..." Annabeth spoke.</b></p>'
        paragraphs, prev = el.do_embedded_paragraph(make_args(embedded=True), line, self.BOOK, 0, [0, 0, 1],
                                                    el.ELLIPSIS_REGEX)
        assert paragraphs is None and prev == [0, 0, 1]


class TestTrimMissReport:
    def test_unplaceable_start_is_reported(self, capsys):
        el.trim_lines(make_args(verbose=True), ["Instantly, I felt better. Strength surged back."],
                      ['"Someone inside the Camp."', "Instantly, I felt better."], ((0, 0), (0, 0)), None, False)
        assert "Trim Not Found: start" in capsys.readouterr().out

    def test_placed_fragments_are_not_reported(self, capsys):
        el.trim_lines(make_args(verbose=True), ["alpha beta gamma delta epsilon"],
                      ["alpha beta", "delta epsilon"], ((0, 0), (0, 0)), None, False)
        assert "Trim Not Found" not in capsys.readouterr().out

    def test_finish_not_found_in_the_book_is_not_reported(self, capsys):
        el.trim_lines(make_args(verbose=True), ["alpha beta gamma", "delta epsilon"],
                      ["alpha beta", "zeta eta theta"], ((0, 0), None), None, False)
        assert "Trim Not Found" not in capsys.readouterr().out


class TestFilterByMiddle:
    def test_no_middle_instances_passthrough(self):
        starts = [(0, 1)]
        finishes = [(0, 5)]
        result = el.filter_by_middle(starts, finishes, [])
        assert result == (starts, finishes)

    def test_empty_middle_list_passthrough(self):
        starts = [(0, 1)]
        finishes = [(0, 5)]
        result = el.filter_by_middle(starts, finishes, [[]])
        assert result == (starts, finishes)

    def test_middle_within_range_keeps_pair(self):
        starts = [(0, 1)]
        finishes = [(0, 5)]
        middles = [[(0, 3)]]
        good_starts, good_finishes = el.filter_by_middle(starts, finishes, middles)
        assert (0, 1) in good_starts
        assert (0, 5) in good_finishes

    def test_middle_outside_range_eliminates_pair_falls_back(self):
        starts = [(0, 1)]
        finishes = [(0, 5)]
        middles = [[(0, 8)]]
        good_starts, good_finishes = el.filter_by_middle(starts, finishes, middles)
        # All pairs eliminated → fallback to original
        assert good_starts == starts
        assert good_finishes == finishes

    def test_middle_eliminates_finish_with_no_valid_start(self):
        # Middle at line 12 falls in (1,15) and (10,15) but not in (1,5) or (10,5)
        # so finish (0,5) has no valid pairing and is removed; finish (0,15) is kept
        starts = [(0, 1), (0, 10)]
        finishes = [(0, 5), (0, 15)]
        middles = [[(0, 12)]]
        good_starts, good_finishes = el.filter_by_middle(starts, finishes, middles)
        assert (0, 5) not in good_finishes
        assert (0, 15) in good_finishes
        assert (0, 1) in good_starts
        assert (0, 10) in good_starts

    def test_middle_on_boundary_is_valid(self):
        starts = [(0, 3)]
        finishes = [(0, 3)]
        middles = [[(0, 3)]]  # same line as start/finish
        good_starts, good_finishes = el.filter_by_middle(starts, finishes, middles)
        assert (0, 3) in good_starts

    def test_no_middle_instances_in_chapter_skips_constraint(self):
        starts = [(0, 1)]
        finishes = [(0, 5)]
        middles = [[(1, 3)]]  # different chapter → constraint skipped
        good_starts, good_finishes = el.filter_by_middle(starts, finishes, middles)
        assert (0, 1) in good_starts
        assert (0, 5) in good_finishes


class TestChooseInstances:
    def test_both_empty_returns_none_none(self):
        assert el.choose_instances([], [], [], -1, None) == (None, None)

    def test_only_finish_instances(self):
        start_pos, finish_pos = el.choose_instances([], [(0, 3)], [], -1, None)
        assert start_pos is None
        assert finish_pos == (0, 3)

    def test_only_start_instances(self):
        start_pos, finish_pos = el.choose_instances([(0, 2)], [], [], -1, None)
        assert start_pos == (0, 2)
        assert finish_pos is None

    def test_both_instances_same_chapter(self):
        start_pos, finish_pos = el.choose_instances([(0, 1)], [(0, 4)], [], -1, None)
        assert start_pos == (0, 1)
        assert finish_pos == (0, 4)

    def test_different_chapter_no_common_returns_none(self):
        start_pos, finish_pos = el.choose_instances([(0, 1)], [(1, 4)], [], 0, None)
        # After find_chapter_indexes with chapter 0: starts=[(0,1)], finishes=[]
        assert start_pos == (0, 1)
        assert finish_pos is None

    def test_middle_filters_wrong_pair(self):
        # Start at line 1, finish at line 5; middle only matches line 8 (outside range)
        # → filter eliminates the pair → falls back to unfiltered
        starts = [(0, 1)]
        finishes = [(0, 5)]
        middles = [[(0, 8)]]
        start_pos, finish_pos = el.choose_instances(starts, finishes, middles, -1, None)
        # Fallback: pair still used
        assert start_pos == (0, 1)
        assert finish_pos == (0, 5)

    def test_middle_keeps_valid_pair(self):
        # Two possible (start, finish) pairs; middle disambiguates to second one
        starts = [(0, 1), (0, 10)]
        finishes = [(0, 5), (0, 15)]
        middles = [[(0, 12)]]  # only falls between (10, 15)
        start_pos, finish_pos = el.choose_instances(starts, finishes, middles, -1, None)
        assert start_pos == (0, 10)
        assert finish_pos == (0, 15)


class TestChooseByPrev:
    def test_prev_none_returns_unchanged(self):
        starts = [(0, 3)]
        finishes = [(0, 7)]
        assert el.choose_by_prev(starts, finishes, 0, None) == (starts, finishes)

    def test_prev_different_chapter_returns_unchanged(self):
        starts = [(0, 3)]
        finishes = [(0, 7)]
        prev = [1, 2, 0]
        assert el.choose_by_prev(starts, finishes, 0, prev) == (starts, finishes)

    def test_narrows_to_closest_start_after_prev(self):
        starts = [(0, 1), (0, 5), (0, 9)]
        finishes = [(0, 6), (0, 10)]
        prev = [0, 4, 0]
        new_starts, new_finishes = el.choose_by_prev(starts, finishes, 0, prev)
        # Closest start >= 4 is 5
        assert new_starts == [(0, 5)]

    def test_no_start_instances_uses_finish(self):
        starts = []
        finishes = [(0, 3), (0, 8)]
        prev = [0, 2, 0]
        new_starts, new_finishes = el.choose_by_prev(starts, finishes, 0, prev)
        assert new_finishes == [(0, 3)]

    def test_no_start_above_prev_returns_unchanged(self):
        starts = [(0, 1)]
        finishes = [(0, 4)]
        prev = [0, 10, 0]
        new_starts, new_finishes = el.choose_by_prev(starts, finishes, 0, prev)
        assert new_starts == starts
        assert new_finishes == finishes


# ===========================================================================
# Section 7: ellipsis.py — locate_fragment and get_trim_parameters
# ===========================================================================

class TestLocateFragment:
    def test_exact_match_returns_positions(self):
        result = el.locate_fragment(make_args(), ["the", "quick", "brown", "fox"], ["quick", "brown"])
        assert result == (1, 2)

    def test_mismatch_returns_none(self):
        result = el.locate_fragment(make_args(), ["the", "slow", "brown", "fox"], ["quick", "brown"])
        assert result is None

    def test_fragment_runs_past_end_returns_none(self):
        result = el.locate_fragment(make_args(), ["the", "quick"], ["quick", "brown"])
        assert result is None

    def test_case_insensitive_match(self):
        assert el.locate_fragment(make_args(), ["The", "Quick"], ["the", "quick"]) == (0, 1)

    def test_single_word_fragment(self):
        assert el.locate_fragment(make_args(), ["hello", "world"], ["world"]) == (1, 1)

    def test_fragment_of_only_punctuation_returns_none(self):
        assert el.locate_fragment(make_args(), ["hello", "world"], ['"']) is None

    def test_dropped_hyphen_lines_up(self):
        # The book's one word "electric-blue" against the fic's two.
        complete = "balled up the electric-blue socks, leaving me".split()
        fragment = "the electric blue socks".split()
        assert el.locate_fragment(make_args(), complete, fragment) == (2, 4)

    def test_dash_joined_book_word_lines_up(self):
        complete = "raised his sword—Mr. Brunner smiled".split()
        fragment = "his sword Mr. Brunner".split()
        assert el.locate_fragment(make_args(), complete, fragment) == (1, 3)

    def test_standalone_quote_mark_in_book_is_skipped(self):
        complete = ["he", "said", "“", "farewell", "now"]
        assert el.locate_fragment(make_args(), complete, ["said", "farewell"]) == (1, 3)

    def test_match_ending_mid_word_covers_the_whole_word(self):
        # The fragment stops at "electric"; the cut belongs after "electric-blue".
        complete = "the electric-blue socks".split()
        assert el.locate_fragment(make_args(), complete, ["the", "electric"]) == (0, 1)

    def test_last_word_may_be_a_prefix(self):
        complete = "I frowned, thinking it over".split()
        assert el.locate_fragment(make_args(), complete, ["frowned,", "think"]) == (1, 2)

    def test_earlier_words_must_match_whole(self):
        complete = "I frowned, thinking it over".split()
        assert el.locate_fragment(make_args(), complete, ["frown", "thinking"]) is None


class TestPieces:
    def test_round_trip_is_exact(self):
        line = "too—Mr. Brunner’s  half-blood life\xa0They — said"
        pieces, joiners = el.split_pieces(line)
        assert el.join_pieces(pieces, joiners) == line

    def test_splits_at_dashes_hyphens_and_nbsp(self):
        pieces, _ = el.split_pieces("too—Mr. electric-blue lead.\xa0They")
        assert pieces == ["too", "Mr.", "electric", "blue", "lead.", "They"]

    def test_join_leaves_off_the_joiner_at_the_cut(self):
        pieces, joiners = el.split_pieces("class, too—Mr. Brunner")
        assert el.join_pieces(pieces, joiners, 2) == "Mr. Brunner"

    def test_attached_punctuation_stays_with_its_word(self):
        args = make_args()
        pieces, joiners = el.split_pieces("I didn’t—” he said")
        assert el.attached_end(args, pieces, joiners, 1) == 2

    def test_text_before_keeps_the_books_dash(self):
        pieces, joiners = el.split_pieces("I know—it sounds")
        assert el.text_before(pieces, joiners, 2) == "I know—"

    def test_text_before_can_leave_the_dash_to_the_fic(self):
        pieces, joiners = el.split_pieces("I know—it sounds")
        assert el.text_before(pieces, joiners, 2, keep_dash=False) == "I know"

    def test_starts_with_dash(self):
        assert el.starts_with_dash("- it sounds")
        assert not el.starts_with_dash("it sounds")

    def test_edge_candidates_whole_word_then_piece(self):
        pieces, joiners = el.split_pieces("Camp Half-Blood.” Then")
        assert el.edge_candidates(pieces, joiners, 2, 2) == ("Half-Blood.”", "Blood.”")


class TestFixEdgeWordCandidates:
    def test_whole_word_candidate_matches_first(self):
        args = make_args()
        result = el.fix_edge_word(args, '"Iris-messaging," Annabeth', ("“Iris-messaging,”", "“Iris"), 0)
        assert result == "“Iris-messaging,” Annabeth"

    def test_falls_back_to_the_piece(self):
        args = make_args()
        result = el.fix_edge_word(args, "Camp Half Blood.", ("Half-Blood.”", "Blood.”"), -1)
        assert result == "Camp Half Blood.”"


class TestTrimInsideWords:
    def test_cut_after_dash_keeps_the_next_word(self):
        args = make_args()
        lines = ["I’d miss Latin class, too—Mr. Brunner’s crazy days.", "Next line here."]
        tokens = ["I'd miss Latin class, too -", "Next line here."]
        rest_of_first, _, _, _, _ = el.trim_lines(args, lines, tokens, [(0, 0), (0, 1)], None, False)
        assert rest_of_first == "Mr. Brunner’s crazy days."

    def test_cut_after_nbsp_keeps_the_next_word(self):
        args = make_args()
        lines = ["It wrapped around me like sheets of lead.\xa0They have misled you.", "Next line here."]
        tokens = ["It wrapped around me like sheets of lead.", "Next line here."]
        rest_of_first, _, _, _, _ = el.trim_lines(args, lines, tokens, [(0, 0), (0, 1)], None, False)
        assert rest_of_first == "They have misled you."

    def test_prefix_of_end_keeps_the_books_dash(self):
        args = make_args()
        lines = ["First line here.", "stealing from the tourists—and dumped her lunch"]
        tokens = ["First line here.", "and dumped her lunch"]
        _, _, prefix_of_end, _, _ = el.trim_lines(args, lines, tokens, [(0, 0), (0, 1)], None, False)
        assert prefix_of_end == "stealing from the tourists—"

    def test_prefix_of_end_leaves_the_dash_to_the_fic(self):
        args = make_args()
        lines = ["First line here.", "Roman stuff. I know—it sounds like torture."]
        tokens = ["First line here.", "- it sounds like torture."]
        _, _, prefix_of_end, _, _ = el.trim_lines(args, lines, tokens, [(0, 0), (0, 1)], None, False)
        assert prefix_of_end == "Roman stuff. I know"


class TestSingleLinePrev:
    def test_prev_is_the_finish_position_without_double_counting(self):
        args = make_args()
        line = "w0 w1 w2 w3 start here w6 w7 finish there w10 w11"
        _, _, _, prev_pos, _ = el.trim_lines(args, [line], ["start here", "finish there"],
                                             [(0, 0), (0, 0)], None, False)
        assert prev_pos == 9

    def test_finish_is_only_searched_for_after_the_start(self):
        # "the end" also occurs before the start fragment; the later copy is the finish.
        args = make_args()
        line = "the end came first then start here middle words the end"
        rest, _, _, prev_pos, _ = el.trim_lines(args, [line], ["start here", "the end"],
                                                [(0, 0), (0, 0)], None, False)
        assert rest == "middle words"
        assert prev_pos == 10


class TestTrimDropsBlankParagraphs:
    def test_blank_intervening_paragraphs_are_dropped(self):
        args = make_args()
        lines = ["alpha beta gamma", "\xa0", "delta epsilon", " ", "zeta eta theta"]
        tokens = ["alpha beta", "zeta eta"]
        _, intervening, _, _, _ = el.trim_lines(args, lines, tokens, [(0, 0), (0, 4)], None, False)
        assert intervening == ["delta epsilon"]


class TestSettlePrev:
    def test_unchanged_when_the_finish_was_found_whole(self):
        arrays = [["alpha beta gamma delta"]]
        assert el.settle_prev(make_args(), arrays, [0, 0, 1], ["a b", "c d"], ["a b", "c d"]) == [0, 0, 1]

    def test_moves_past_the_rest_of_a_shortened_finish(self):
        # The fic's "I had started to believe him." against the book's "I’d started…":
        # prev ends at "him.", so a quote starting at "Then" can still be found.
        arrays = [["but I’d started to believe him. Then the next quote begins here."]]
        prev = el.settle_prev(make_args(), arrays, [0, 0, 1],
                              ["a b", "but I had started to believe him."], ["a b", "but I"])
        assert prev == [0, 0, 5]

    def test_moves_to_paragraph_end_when_the_rest_does_not_line_up(self):
        arrays = [["alpha beta gamma delta"]]
        prev = el.settle_prev(make_args(), arrays, [0, 0, 1], ["a b", "but I had started"], ["a b", "but I"])
        assert prev == [0, 0, 3]

    def test_moves_to_paragraph_end_when_the_rest_starts_too_far_on(self):
        arrays = [["but I’d gone off somewhere else, started to believe him."]]
        prev = el.settle_prev(make_args(), arrays, [0, 0, 1],
                              ["a b", "but I had started to believe him."], ["a b", "but I"])
        assert prev == [0, 0, 9]

    def test_none_stays_none(self):
        assert el.settle_prev(make_args(), [["a"]], None, ["a"], ["b"]) is None


class TestGetTrimParameters:
    def test_finds_match_at_start(self):
        args = make_args()
        complete = ["hello", "world", "today"]
        fragment = ["hello", "world"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        assert start == 0
        assert end == 1

    def test_finds_match_mid_sentence(self):
        args = make_args()
        complete = ["the", "quick", "brown", "fox"]
        fragment = ["quick", "brown"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        assert start == 1
        assert end == 2

    def test_no_match_returns_zero_and_last(self):
        args = make_args()
        complete = ["apple", "banana", "cherry"]
        fragment = ["mango", "papaya"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        assert start == 0
        assert end == 2  # len - 1

    def test_first_word_matches_but_rest_does_not(self):
        args = make_args()
        complete = ["hello", "there", "world"]
        fragment = ["hello", "universe"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        # first_case = 0, full compare fails, returns (0, last)
        assert start == 0
        assert end == 2

    def test_leading_quote_skipped(self):
        # Fragment starts with a bare '"' that cleans to empty — the match should
        # still find the content words in the book line.
        args = make_args()
        complete = "the stone rolled slowly down the hill".split()
        fragment = ['"', "the", "stone", "rolled"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        assert start == 0
        assert end == 2  # "rolled" is index 2

    def test_dropped_hyphen_finds_the_true_end(self):
        # Word-by-word matching used to fail here and drop the rest of the line.
        complete = "Her two friends balled up the electric-blue socks, leaving me wondering".split()
        fragment = "Her two friends balled up the electric blue socks".split()
        assert el.get_trim_parameters(make_args(), complete, fragment) == (0, 7)

    def test_leading_curly_quote_skipped(self):
        # Curly opening quote also cleans to empty and should be skipped.
        args = make_args()
        complete = ["he", "said", "farewell"]
        fragment = ["“", "he", "said"]
        start, end = el.get_trim_parameters(args, complete, fragment)
        assert start == 0
        assert end == 1


# ===========================================================================
# Section 8: ellipsis.py — trim_lines branches
# ===========================================================================

class TestTrimLines:
    def _args(self):
        return make_args()

    def test_single_line_middle_text_extracted(self):
        # Single book line: rest_of_first is text between start and end fragments.
        args = self._args()
        lines = ["the quick brown fox jumps over"]
        tokens = ["quick brown", "fox jumps"]
        positions = [(0, 1), (0, 3)]
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, None, False)
        # "quick brown" ends at index 2; "fox" starts at 3 → middle is nothing
        assert intervening == []
        assert prefix == ""

    def test_multi_line_rest_of_first_and_prefix_of_end(self):
        args = self._args()
        lines = ["ignore this start then more", "middle line", "end result here after"]
        tokens = ["this start", "result here"]
        positions = [(0, 1), (2, 1)]
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, None, False)
        # rest_of_first: words after "start" on first line
        assert "then" in rest or "more" in rest
        # intervening: middle line
        assert intervening == ["middle line"]
        # prefix_of_end: words before "result" on last line
        assert "end" in prefix

    def test_start_position_none_rest_includes_full_first_line(self):
        args = self._args()
        lines = ["word one two three", "end result here"]
        tokens = ["", "result here"]
        positions = [None, (1, 0)]
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, None, False)
        assert "word" in rest

    def test_finish_position_none_prefix_is_full_last_line(self):
        args = self._args()
        lines = ["alpha beta gamma", "delta epsilon zeta"]
        tokens = ["alpha beta", ""]
        positions = [(0, 0), None]
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, None, False)
        assert "zeta" in prefix

    def test_use_prev_starts_from_prev_word_pos(self):
        args = self._args()
        lines = ["word0 word1 word2 word3", "end word here"]
        tokens = ["word2 word3", "end word"]
        positions = [None, (1, 0)]
        prev = [0, 0, 1]  # prev[2]=1 → from_pos = 2
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, prev, True)
        assert "word2" in rest

    def test_use_prev_line_exhausted_pops_first_line(self):
        args = self._args()
        lines = ["word0 word1", "start end words"]
        tokens = ["start end", "words"]
        positions = [None, (1, 0)]
        prev = [0, 0, 1]  # prev[2]=1, len=2, NOT > prev[2]+2
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, prev, True)
        # first line popped; rest comes from second line
        assert "start" in rest or "end" in rest


# ===========================================================================
# Section 9: ellipsis.py — get_ellipsis_filename
# ===========================================================================

class TestGetEllipsisFilename:
    def test_simple_filename_no_path(self, tmp_path):
        result = el.get_ellipsis_filename(str(tmp_path / "myfic.epub"))
        assert result == str(tmp_path / "ellipsis_myfic.epub")

    def test_filename_with_existing_file(self, tmp_path):
        # Create the first candidate so it gets a numbered suffix
        (tmp_path / "ellipsis_myfic.epub").touch()
        result = el.get_ellipsis_filename(str(tmp_path / "myfic.epub"))
        assert result == str(tmp_path / "ellipsis_myfic_1.epub")

    def test_filename_with_two_existing(self, tmp_path):
        (tmp_path / "ellipsis_myfic.epub").touch()
        (tmp_path / "ellipsis_myfic_1.epub").touch()
        result = el.get_ellipsis_filename(str(tmp_path / "myfic.epub"))
        assert result == str(tmp_path / "ellipsis_myfic_2.epub")

    def test_path_with_directory(self, tmp_path):
        subdir = tmp_path / "books"
        subdir.mkdir()
        result = el.get_ellipsis_filename(str(subdir / "myfic.epub"))
        assert result == str(subdir / "ellipsis_myfic.epub")


# ===========================================================================
# Section 10: ellipsis.py — get_tags
# ===========================================================================

class TestGetTags:
    def test_simple_p_tag(self):
        line = '<p class="calibre1">Some text</p>'
        start, end = el.get_tags(line)
        assert start.startswith('<p')
        assert '</p>' in end

    def test_no_bold_in_paragraph_tags(self):
        line = '<p class="calibre1">Quote text</p>'
        start, end = el.get_tags(line)
        assert '<b>' not in start
        assert '</b>' not in end

    def test_raises_on_non_paragraph_line(self):
        with pytest.raises(ValueError):
            el.get_tags('<div>something</div>')

    def test_line_with_leading_span(self):
        line = '<p class="foo"><span class="bar">text</span></p>'
        start, end = el.get_tags(line)
        assert '<p' in start
        assert '</p>' in end


# ===========================================================================
# Section 11: book_functions.py — get_heading
# ===========================================================================

class TestGetHeading:
    def _make_soup(self, html):
        from bs4 import BeautifulSoup
        return BeautifulSoup(html, 'html.parser')

    def test_finds_h1(self):
        soup = self._make_soup("<h1>Chapter One</h1><p>body</p>")
        assert bf.get_heading(soup, "file.xhtml") == "Chapter One"

    def test_finds_h2_when_no_h1(self):
        soup = self._make_soup("<h2>Chapter Two</h2><p>body</p>")
        assert bf.get_heading(soup, "file.xhtml") == "Chapter Two"

    def test_returns_default_when_no_heading(self):
        soup = self._make_soup("<p>no heading here</p>")
        assert bf.get_heading(soup, "file.xhtml") == "Chapter X"


# ===========================================================================
# Section 12: ellipsis.py — check_files
# ===========================================================================

class TestCheckFiles:
    def test_both_files_exist(self, tmp_path):
        fic = tmp_path / "fic.epub"
        book = tmp_path / "book.epub"
        fic.touch()
        book.touch()
        args = argparse.Namespace(fic_filename=str(fic), book_filename=str(book))
        el.check_files(args)  # should not raise

    def test_fic_missing_exits(self, tmp_path):
        book = tmp_path / "book.epub"
        book.touch()
        args = argparse.Namespace(
            fic_filename=str(tmp_path / "missing.epub"),
            book_filename=str(book),
        )
        with pytest.raises(SystemExit):
            el.check_files(args)

    def test_book_missing_exits(self, tmp_path):
        fic = tmp_path / "fic.epub"
        fic.touch()
        args = argparse.Namespace(
            fic_filename=str(fic),
            book_filename=str(tmp_path / "missing.epub"),
        )
        with pytest.raises(SystemExit):
            el.check_files(args)


# ===========================================================================
# Section 13: ellipsis.py — do_print
# ===========================================================================

class TestDoPrint:
    def test_verbose_true_prints(self, capsys):
        args = make_args(verbose=True)
        el.do_print(args, "hello")
        assert "hello" in capsys.readouterr().out

    def test_verbose_false_silent(self, capsys):
        args = make_args(verbose=False)
        el.do_print(args, "hello")
        assert capsys.readouterr().out == ""


# ===========================================================================
# Section 14: ellipsis.py — get_ellipsis_filename bare path (no "/")
# ===========================================================================

class TestGetEllipsisFilenameBare:
    def test_bare_filename_hits_empty_path_dir(self, monkeypatch):
        # When there's no "/" in the path, path_dir = "", so the name stays bare
        monkeypatch.chdir("/tmp")
        result = el.get_ellipsis_filename("somefic.epub")
        assert result == "ellipsis_somefic.epub"


# ===========================================================================
# Section 15: ellipsis.py — assemble_line branches
# ===========================================================================

class TestAssembleLine:
    def _args(self):
        return make_args()

    def test_no_instances_returns_none(self):
        args = self._args()
        result = el.assemble_line(args, [[""]], ([], []), -1, ["", ""], "test", None)
        assert result == (None, -1, None, None)

    def test_only_start_instance_single_line(self):
        args = self._args()
        arrays = [["alpha beta gamma"]]
        instances = ([(0, 0)], [])
        tokens = ["alpha beta", ""]
        middle_parts, chapter, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        assert chapter == 0

    def test_only_finish_instance_single_line(self):
        args = self._args()
        arrays = [["alpha beta gamma"]]
        instances = ([], [(0, 0)])
        tokens = ["", "beta gamma"]
        middle_parts, chapter, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        assert chapter == 0

    def test_both_instances_two_lines(self):
        args = self._args()
        arrays = [["alpha beta gamma", "delta epsilon zeta"]]
        instances = ([(0, 0)], [(0, 1)])
        tokens = ["alpha beta", "epsilon zeta"]
        middle_parts, chapter, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        # Two-line book span: intervening is empty (no lines between line 0 and line 1)
        assert middle_parts[1] == []

    def test_finish_at_line_2_prev_none_backtracks(self):
        # start_pos==None, start>=2, prev==None → start = finish - 2
        args = self._args()
        arrays = [["line zero", "line one", "alpha beta gamma"]]
        instances = ([], [(0, 2)])
        tokens = ["", "alpha beta gamma"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        # 3-line book span: intervening has 1 line
        assert len(middle_parts[1]) == 1

    def test_finish_long_line_fragment_at_start_adds_context(self):
        # start_pos==None, finish line is 31 words but fragment only covers first 2 →
        # trimmed count is 2, so context is still added
        args = self._args()
        long_line = " ".join(f"word{i}" for i in range(31))
        arrays = [["line zero", "line one", long_line]]
        instances = ([], [(0, 2)])
        tokens = ["", "word0 word1"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        assert len(middle_parts[1]) == 1  # intervening has 1 line (3-line span)

    def test_finish_long_line_fragment_at_end_no_context(self):
        # start_pos==None, finish line is 31 words and fragment covers up to the last word →
        # trimmed count is 31 > 30, so no context is added
        args = self._args()
        long_line = " ".join(f"word{i}" for i in range(31))
        arrays = [["line zero", "line one", long_line]]
        instances = ([], [(0, 2)])
        tokens = ["", "word29 word30"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        # 1-line book span: no intervening
        assert middle_parts[1] == []

    def test_finish_at_line_2_prev_different_chapter(self):
        # start_pos==None, start>=2, prev from a different chapter → start = finish - 2
        args = self._args()
        arrays = [["line zero", "line one", "alpha beta gamma"]]
        instances = ([], [(0, 2)])
        tokens = ["", "alpha beta gamma"]
        prev = [1, 1, 0]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", prev)
        assert middle_parts is not None
        assert len(middle_parts[1]) == 1  # 3-line span → 1 intervening

    def test_finish_only_prev_too_far_backtracks(self):
        # start_pos==None, start>=2, prev in same chapter but distance > 3 → start = finish - 2
        args = self._args()
        arrays = [["l0", "l1", "l2", "l3", "l4", "l5", "alpha beta gamma"]]
        instances = ([], [(0, 6)])
        tokens = ["", "alpha beta gamma"]
        prev = [0, 2, 0]  # distance = 6 - 2 = 4 > 3
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", prev)
        assert middle_parts is not None
        assert len(middle_parts[1]) == 1  # 3-line span (indices 4,5,6) → 1 intervening

    def test_finish_only_prev_after_finish_backtracks(self):
        # start_pos==None, start>=2, finish < prev[1] → start = finish - 2
        args = self._args()
        arrays = [["l0", "l1", "alpha beta gamma", "l3", "l4"]]
        instances = ([], [(0, 2)])
        tokens = ["", "alpha beta gamma"]
        prev = [0, 4, 0]  # finish (2) < prev[1] (4)
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", prev)
        assert middle_parts is not None
        assert len(middle_parts[1]) == 1  # 3-line span (indices 0,1,2) → 1 intervening

    def test_long_span_with_confident_ends_is_kept_whole(self):
        # Both ends matched on 3+ word fragments: every paragraph between is restored.
        args = self._args()
        arrays = [[f"line {i} alpha beta" for i in range(20)]]
        instances = ([(0, 0)], [(0, 15)])
        tokens = ["line 0 alpha", "line 15 alpha"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        assert middle_parts[1] == arrays[0][1:15]

    def test_long_span_with_short_end_is_refused(self):
        # A 2-word fragment is too common to trust across a long span.
        args = self._args()
        arrays = [[f"word{i} end" for i in range(20)]]
        instances = ([(0, 0)], [(0, 15)])
        tokens = ["word0 end", "word15 end"]
        result = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert result == (None, -1, None, None)

    def test_short_span_with_short_ends_is_still_restored(self):
        args = self._args()
        arrays = [[f"word{i} end" for i in range(20)]]
        instances = ([(0, 0)], [(0, 10)])
        tokens = ["word0 end", "word10 end"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        assert middle_parts is not None
        assert len(middle_parts[1]) == 9

    def test_open_finish_anchors_on_last_found_middle(self):
        # 'a b c ... d e ...': the finish is open, so 'd e' locates the last paragraph
        # and the text runs to its end.
        args = self._args()
        arrays = [["alpha beta gamma delta", "epsilon zeta", "eta theta iota kappa"]]
        instances = [[(0, 0)], [(0, 2)], []]
        tokens = ["alpha beta gamma", "eta theta", ""]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        rest_of_first, intervening, prefix_of_end = middle_parts
        assert rest_of_first == "delta"
        assert intervening == ["epsilon zeta"]
        assert prefix_of_end == "eta theta iota kappa"

    def test_open_start_anchors_on_first_found_middle(self):
        # '... a b ... c d e': the start is open, so 'a b' locates the first paragraph
        # and the text is taken from its beginning.
        args = self._args()
        arrays = [["alpha beta gamma delta", "epsilon zeta", "eta theta iota kappa"]]
        instances = [[], [(0, 0)], [(0, 2)]]
        tokens = ["", "beta gamma", "eta theta iota"]
        middle_parts, _, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", None)
        rest_of_first, intervening, prefix_of_end = middle_parts
        assert rest_of_first == "alpha beta gamma delta"
        assert intervening == ["epsilon zeta"]

    def test_finish_only_same_chapter_prev_rewinds_start(self):
        # start_pos==None, start>=2, prev in same chapter → start = prev[1], do_prev = True
        args = self._args()
        arrays = [["line zero", "line one", "alpha beta gamma"]]
        instances = ([], [(0, 2)])
        tokens = ["", "alpha beta gamma"]
        prev = [0, 1, 0]  # same chapter, prev ended at line 1 word 0
        middle_parts, chapter, _, _ = el.assemble_line(args, arrays, instances, -1, tokens, "test", prev)
        assert middle_parts is not None
        assert chapter == 0


# ===========================================================================
# Section 16: ellipsis.py — trim_lines line 427 (use_prev, single exhausted line)
# ===========================================================================

class TestTrimLinesSingleExhausted:
    def test_use_prev_single_line_fully_consumed(self):
        # use_prev=True, single line, words <= prev[2]+2 and len(lines)==1 → from_pos=0
        args = make_args()
        lines = ["a b"]          # 2 words
        tokens = ["", "a b"]
        positions = [None, (0, 0)]
        prev = [0, 0, 2]         # prev[2]=2, prev[2]+2=4 > 2 is False; only 1 line
        rest, intervening, prefix, _, _ = el.trim_lines(args, lines, tokens, positions, prev, True)
        # "a b" found at position 0 by get_end_start_pos → from_pos=0, to_pos=0 → rest=""
        assert intervening == []
        assert prefix == ""


# ===========================================================================
# Section 17: ellipsis.py — choose_instances line 541
# ===========================================================================

class TestChooseInstancesNoCommonChapter:
    def test_instances_in_different_chapters_returns_none_none(self):
        # Both non-empty but no shared chapter → find_common_chapters returns [] →
        # choose_by_proximity and choose_by_prev leave them empty → None, None
        start_pos, finish_pos = el.choose_instances([(0, 1)], [(1, 4)], [], -1, None)
        assert start_pos is None
        assert finish_pos is None


# ===========================================================================
# Section 18: ellipsis.py — choose_by_prev lines 580 and 588
# ===========================================================================

class TestChooseByPrevEdgeCases:
    def test_finish_all_before_chosen_start_returns_unchanged(self):
        # start found (line 5), but finish (line 2) is before it → finish_index=None → line 580
        starts = [(0, 5)]
        finishes = [(0, 2)]
        prev = [0, 4, 0]
        new_starts, new_finishes = el.choose_by_prev(starts, finishes, 0, prev)
        assert new_starts == [(0, 5)]
        assert new_finishes == [(0, 2)]

    def test_no_start_finish_before_prev_returns_unchanged(self):
        # No starts; finish (line 2) is before prev (line 5) → finish_index=None → line 588
        starts = []
        finishes = [(0, 2)]
        prev = [0, 5, 0]
        new_starts, new_finishes = el.choose_by_prev(starts, finishes, 0, prev)
        assert new_starts == []
        assert new_finishes == [(0, 2)]


# ===========================================================================
# Section 19: search.py — lookup_fragments long-fragment branch (lines 36-42)
# ===========================================================================

class TestLookupWordBoundaries:
    def test_short_fragment_must_start_on_a_word(self):
        args = make_args()
        assert sr.lookup_fragments(args, "he said.", [["Then she said."]]) == []

    def test_short_fragment_may_stop_mid_word(self):
        # Fics drop letters: "think" for the book's "thinking".
        args = make_args()
        assert sr.lookup_fragments(args, "frowned, think", [["I frowned, thinking it over."]]) == [(0, 0)]

    def test_long_fragment_must_start_on_a_word(self):
        args = make_args()
        arrays = [["she ran up the hill fast"]]
        assert sr.lookup_fragments(args, "he ran up the hill", arrays) == []

    def test_dropped_hyphen_still_matches_short(self):
        args = make_args()
        assert sr.lookup_fragments(args, "Half Blood", [["Camp Half-Blood is home."]]) == [(0, 0)]

    def test_dropped_hyphen_still_matches_long(self):
        args = make_args()
        arrays = [["then hiked up Half-Blood Hill to the pine"]]
        assert sr.lookup_fragments(args, "hiked up Half Blood Hill", arrays) == [(0, 0)]

    def test_short_fragment_matches_across_a_line_break(self):
        # A match elsewhere stops the spaceless fallback, which would otherwise hide this.
        args = make_args()
        arrays = [["He cleared\nhis throat.", "He cleared his desk."]]
        assert sr.lookup_fragments(args, "He cleared his", arrays) == [(0, 0), (0, 1)]

    def test_dropped_hyphen_matches_precleaned_arrays(self):
        args = make_args()
        arrays = sr.BookArrays([["Camp Half-Blood is home."]],
                               [[sr.clean_fragment(args, "Camp Half-Blood is home.", ["total"])]],
                               [[sr.clean_fragment(args, "Camp Half-Blood is home.", sr.LOOKUP_TAGS_MODES)]])
        assert sr.lookup_fragments(args, "Half Blood", arrays) == [(0, 0)]


class TestSpacelessMatching:
    def test_find_spaceless_joined_word(self):
        assert sr.find_spaceless(["non", "mortal", "transactions"], ["nonmortal", "transactions"]) == (0, 2)

    def test_find_spaceless_split_word(self):
        assert sr.find_spaceless(["the", "pileup", "and"], ["pile", "up", "and"]) == (1, 2)

    def test_find_spaceless_must_start_on_a_token(self):
        assert sr.find_spaceless(["she", "said"], ["he", "said"]) is None

    def test_lookup_falls_back_to_spaceless(self):
        args = make_args()
        arrays = [["for non-mortal transactions whatever that meant"]]
        assert sr.lookup_fragments(args, "for nonmortal transactions", arrays) == [(0, 0)]

    def test_lookup_fallback_ignores_case_and_quote_style(self):
        args = make_args()
        assert sr.lookup_fragments(args, 'I said, "who?"', [["I said, “Who?”"]]) == [(0, 0)]

    def test_lookup_fallback_uses_precleaned_arrays(self):
        args = make_args()
        text = "for non-mortal transactions whatever that meant"
        arrays = sr.BookArrays([[text]], [[sr.clean_fragment(args, text, ["total"])]],
                               [[sr.clean_fragment(args, text, sr.LOOKUP_TAGS_MODES)]])
        assert sr.lookup_fragments(args, "for nonmortal transactions", arrays) == [(0, 0)]

    def test_locate_fragment_falls_back_to_spaceless(self):
        complete = "handy for non-mortal transactions—whatever that meant.".split()
        fragment = "for nonmortal transactions".split()
        assert el.locate_fragment(make_args(), complete, fragment) == (1, 3)


class TestLookupFragmentsLong:
    def test_long_fragment_found(self):
        args = make_args()
        arrays = [["the quick brown fox jumped over"]]
        fragment = "quick brown fox jumped"  # 4 words → long_fragment = True
        result = sr.lookup_fragments(args, fragment, arrays)
        assert (0, 0) in result

    def test_long_fragment_not_found(self):
        args = make_args()
        arrays = [["completely different text here now"]]
        fragment = "quick brown fox jumped"
        result = sr.lookup_fragments(args, fragment, arrays)
        assert result == []

    def test_long_fragment_across_chapters(self):
        args = make_args()
        arrays = [
            ["nothing relevant here at all"],
            ["the quick brown fox jumped over"],
        ]
        fragment = "quick brown fox jumped"
        result = sr.lookup_fragments(args, fragment, arrays)
        assert (1, 0) in result
        assert (0, 0) not in result


# ===========================================================================
# Section 20: search.py — substitute (line 104)
# ===========================================================================

class TestSubstitute:
    def test_basic_replacement(self):
        assert sr.substitute("hello world", "world", "earth") == "hello earth"

    def test_no_match_unchanged(self):
        assert sr.substitute("hello world", "foo", "bar") == "hello world"

    def test_regex_pattern(self):
        assert sr.substitute("abc123", r"\d+", "NUM") == "abcNUM"


# ===========================================================================
# Section 21: book_functions.py — do_tag uncovered branches (lines 97, 107-112, 116-117)
# ===========================================================================

class TestDoTagUncoveredBranches:
    def test_complete_tag_inside_held_paragraph(self):
        # Line 97: COMPLETE tag (e.g. <br/>) encountered while a <p> is held
        text = "<p><br/></p>"
        lines = bf.parse_xhtml(text)
        assert any("<br/>" in l for l in lines)

    def test_special_opening_tag_becomes_own_line(self):
        # Lines 110-112: special tag that is NOT div class="endnote-link" → standalone line
        text = "<html>"
        lines = bf.parse_xhtml(text)
        assert "<html>" in lines

    def test_endnote_link_div_becomes_held(self):
        # Lines 107-108: div class="endnote-link" is held (not a standalone line)
        text = '<div class="endnote-link"><p>content</p></div>'
        lines = bf.parse_xhtml(text)
        assert any("endnote-link" in l for l in lines)

    def test_unmatched_closing_tag_becomes_own_line(self):
        # Lines 116-117: closing tag while nothing is held → standalone line
        text = "</p>"
        lines = bf.parse_xhtml(text)
        assert "</p>" in lines


# ===========================================================================
# Section 2: embedded mode (-e) — bold-marked quote segmentation
# ===========================================================================

class TestStitch:
    def test_joins_with_space_when_boundary_had_one(self):
        assert el.stitch([("one", False), ("two", True)]) == "one two"

    def test_no_space_when_boundary_had_none(self):
        assert el.stitch([('"', False), ("<b>x</b>", False)]) == '"<b>x</b>'

    def test_first_piece_never_gets_leading_space(self):
        assert el.stitch([("one", True)]) == "one"

    def test_skips_empty_pieces(self):
        assert el.stitch([("one", False), ("", True), ("two", True)]) == "one two"

    def test_empty_input(self):
        assert el.stitch([]) == ""


class TestSplitBoldSegments:
    def test_plain_paragraph_has_no_bold(self):
        segments = el.split_bold_segments(make_args(), "<p>She said nothing at all.</p>")
        assert not any(is_bold for is_bold, _, _ in segments)
        assert segments[0][1] == "She said nothing at all."

    def test_bold_span_is_isolated_and_tags_stripped(self):
        segments = el.split_bold_segments(make_args(), '<p>She read "<b>the stone glowed</b>" aloud.</p>')
        assert [(is_bold, text) for is_bold, text, _ in segments] == [
            (False, 'She read "'),
            (True, "the stone glowed"),
            (False, '" aloud.'),
        ]

    def test_strong_counts_as_bold(self):
        segments = el.split_bold_segments(make_args(), "<p><strong>the stone glowed</strong></p>")
        assert [(is_bold, text) for is_bold, text, _ in segments] == [(True, "the stone glowed")]

    def test_records_absence_of_space_at_boundary(self):
        segments = el.split_bold_segments(make_args(), '<p>"<b>the stone</b>"</p>')
        assert segments[1][2] is False

    def test_records_space_at_boundary(self):
        segments = el.split_bold_segments(make_args(), "<p>She read <b>the stone</b> aloud.</p>")
        assert segments[1][2] is True

    def test_merges_bold_separated_only_by_punctuation(self):
        segments = el.split_bold_segments(make_args(), "<p><b>the stone</b>, <b>it glowed</b></p>")
        assert [(is_bold, text) for is_bold, text, _ in segments] == [(True, "the stone, it glowed")]

    def test_merges_bold_with_nothing_between(self):
        segments = el.split_bold_segments(make_args(), "<p><b>the stone</b><b> glowed</b></p>")
        assert [(is_bold, text) for is_bold, text, _ in segments] == [(True, "the stone glowed")]

    def test_does_not_merge_across_narration(self):
        segments = el.split_bold_segments(make_args(), "<p><b>the stone</b> she read <b>it glowed</b></p>")
        assert [is_bold for is_bold, _, _ in segments] == [True, False, True]


class TestEllipsisPredicates:
    def test_has_ellipsis(self):
        assert el.has_ellipsis("one ... two", el.ELLIPSIS_REGEX) is True

    def test_has_no_ellipsis(self):
        assert el.has_ellipsis("one two", el.ELLIPSIS_REGEX) is False

    def test_ends_with_ellipsis(self):
        assert el.ends_with_ellipsis("the stone glowed ...", el.ELLIPSIS_REGEX) is True

    def test_does_not_end_with_ellipsis(self):
        assert el.ends_with_ellipsis("the stone ... glowed", el.ELLIPSIS_REGEX) is False

    def test_starts_with_ellipsis(self):
        assert el.starts_with_ellipsis("... and it glowed", el.ELLIPSIS_REGEX) is True

    def test_does_not_start_with_ellipsis(self):
        assert el.starts_with_ellipsis("and it ... glowed", el.ELLIPSIS_REGEX) is False


class TestStraddles:
    def test_ellipsis_on_both_sides(self):
        assert el.straddles("the stone ...", "... it glowed", el.ELLIPSIS_REGEX) is True

    def test_ellipsis_on_left_only(self):
        assert el.straddles("the stone ...", "it glowed", el.ELLIPSIS_REGEX) is True

    def test_ellipsis_on_right_only(self):
        assert el.straddles("the stone", "... it glowed", el.ELLIPSIS_REGEX) is True

    def test_no_ellipsis_at_boundary(self):
        assert el.straddles("the stone", "it glowed", el.ELLIPSIS_REGEX) is False


class TestGroupQuoteUnits:
    def test_single_bold_span_is_one_quote(self):
        segments = [(False, '"', False), (True, "the stone ... glowed", False)]
        units = el.group_quote_units(segments, el.ELLIPSIS_REGEX)
        assert [kind for kind, _, _, _ in units] == ["plain", "quote"]
        assert units[1][1] == ["the stone ... glowed"]

    def test_straddled_spans_become_one_quote(self):
        segments = [(True, "the stone ...", False),
                    (False, '" she read. "', True),
                    (True, "... it glowed", True)]
        units = el.group_quote_units(segments, el.ELLIPSIS_REGEX)
        assert len(units) == 1
        kind, spans, narrations, _ = units[0]
        assert kind == "quote"
        assert spans == ["the stone ...", "... it glowed"]
        # Raw text plus the spacing either side, so the fic's quote marks survive.
        assert narrations == [('" she read. "', True, True)]

    def test_unstraddled_spans_stay_separate(self):
        segments = [(True, "the stone ... glowed", False),
                    (False, "she read.", True),
                    (True, "the valley ... was silent", True)]
        units = el.group_quote_units(segments, el.ELLIPSIS_REGEX)
        assert [kind for kind, _, _, _ in units] == ["quote", "plain", "quote"]

    def test_plain_only_paragraph(self):
        units = el.group_quote_units([(False, "she said nothing.", False)], el.ELLIPSIS_REGEX)
        assert [kind for kind, _, _, _ in units] == ["plain"]


class TestBuildQuoteSentence:
    def test_single_span_is_unchanged(self):
        assert el.build_quote_sentence(["the stone ... glowed"], el.ELLIPSIS_REGEX) == "the stone ... glowed"

    def test_straddled_boundary_collapses_to_one_gap(self):
        result = el.build_quote_sentence(["the stone ...", "... it glowed"], el.ELLIPSIS_REGEX)
        assert result == "the stone ... it glowed"

    def test_outer_trailing_ellipsis_is_kept(self):
        result = el.build_quote_sentence(["the stone ...", "... it glowed ..."], el.ELLIPSIS_REGEX)
        assert result.endswith("...")


class TestEmitUnchanged:
    def test_bolds_spans_and_interleaves_narration(self):
        pieces = el.emit_unchanged(["the stone", "it glowed"], [("she read.", True, True)], False)
        assert [text for text, _ in pieces] == ["<b>the stone</b>", "she read.", "<b>it glowed</b>"]

    def test_first_span_keeps_its_boundary_spacing(self):
        pieces = el.emit_unchanged(["the stone"], [], False)
        assert pieces == [("<b>the stone</b>", False)]
