#!/usr/bin/env python3

import os
import sys
import argparse
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re

from book_functions import prepare_ebooks, get_heading, parse_xhtml, get_tag_action, do_book_binding
from search import lookup_fragments, clean_fragment

"""
TODO (second pass, after middle-fragment filtering): if start fragment is empty/weak, use a middle fragment as a positional anchor (like prev) to locate the end, then back up for context.

TODO When using calibre to download an anthology, the resultant epub doesn't work, but when downloading the fics separately and EpubMerging, it does.
Look into this.

-> See second instance in code example, an instance of a benign ellipsis sentence finding a match because the parts are too small - consider adding
a cap to these, so matches can only be found with ~2+ words in a fragment?
\-> Re. the above, add a check for if fragments are 0-2/3 long and only the start matches, don't match those.

-> Short fragments can cause spurious cross-chapter matches: e.g. a fic line whose both fragments are short found a match in chapter 26 instead of chapter 0
   during real-epub testing. The determine_chapter vote should usually catch this, but short fragments that happen to match elsewhere can slip through.
   Consider an aggregate confidence score (e.g. total matched words across all fragments) as the acceptance threshold — two short fragments that together
   reach enough words could still be accepted, whereas a single short fragment alone would not. This is more flexible than a per-fragment minimum length.

-> Set a thing so that if there are more than ~10 matches in a chapter, but less than ~10% of them match valid stuff, then kind of pause the execution
and be like, do you want to continue? And have options. (Cos something's definitely off with the quotes being given, maybe an external addition of
funky brackets or something?)
Be like, less than ten percent of these were legit! Do you want to continue, or do you want to stop? And give an example of one of the fragments with
some options of common ways they might be failing. (E.g. weird added punctuation, wrong epub used to compare, quotes consistently too short, etc.)
   

-> Add a tag for works with only short fragments (where they would frequently fall into the ignored category) to alter length considerations to still
    cover most of the breadth of fragments.
-> Add a tag for ignoring speech marks and other extraneous punctuation, so that only alphanumeric characters and .,?! are considered.
-> Figure out getting ebooklib css working.
-> Revisit how deeply to go into tags so we don't lose whole-line markings of stuff like italics for quote lines.

-> Once the chapter has been properly determined, we could run all the searches first just on that determined chapter - we'd only have to do a complete
search if there's no valid fragment found in the chosen chapter.

"""


"""
Options to add:
-p - ignore punctuation (anything but A-Za-z).
-t --trim foo, for if there's something surrounding the fragments that needs pre-trimming since it won't be in the book arrays.
    Check both trimmed and untrimmed versions when doing this option, take the one with more fragments.
    foo = a regex string. Trim the first and last characters iff the character is in the regex provided.
-s --short, for if most of the given fragments will be 1-3 words long - if so, we'll change the settings when processing them.
"""



def main():
    args = get_args()

    check_files(args)

    ellipsis_filename = get_ellipsis_filename(args.fic_filename)

    # fic_htmls, book_arrays are both lists
    output, fic_htmls, book_arrays = prepare_ebooks(args.fic_filename, args.book_filename, args)

    output, toc, spine = process_chapters(args, output, fic_htmls, book_arrays)

    do_book_binding(output, toc, spine, ellipsis_filename)

def get_args():
    parser = argparse.ArgumentParser(
        prog="ellipsis",
        description="Takes a reading-the-books fic and its complementary book, and generates an epub with the ellipsis quotes filled."
    )

    parser.add_argument("fic_filename")
    parser.add_argument("book_filename")
    parser.add_argument("-v", "--verbose", help="Show internal processing.", action="store_true")
    parser.add_argument("-p", "--punctuation", help="Ignore punctuation in short fragment comparisons (1-3 words). Punctuation is already ignored for longer fragments by default.", action="store_true")
    args = parser.parse_args()
    return args

def check_files(args):
    if not os.path.exists(args.fic_filename):
        print(f"Error: fic file {args.fic_filename} does not exist.", file=sys.stderr)
        exit(1)

    if not os.path.exists(args.book_filename):
        print(f"Error: book file {args.book_filename} does not exist.", file=sys.stderr)
        exit(1)

def get_ellipsis_filename(path):
    broken_path = path.split("/")
    if len(broken_path) > 1:
        path_dir = "/".join(broken_path[:len(broken_path) - 1]) + "/"
    else:
        path_dir = ""

    filename = broken_path[len(broken_path) - 1]
    filename = "ellipsis_" + filename
    broken_filename = filename.split(".")
    name = ".".join(broken_filename[:len(broken_filename) - 1])

    num_to_add = 0

    final_filename = ""
    found = False
    while not found:
        if num_to_add == 0:
            path_to_check = path_dir + name + ".epub"
        else:
            path_to_check = path_dir + name + "_" + str(num_to_add) + ".epub"
        
        if not os.path.exists(path_to_check):
            found = True
            if num_to_add == 0:
                final_filename = filename
            else:
                final_filename = name + "_" + str(num_to_add) + ".epub"
            
        else:
            num_to_add += 1


    return final_filename

def do_print(args, string):
    if args.verbose:
        print(string)

def process_chapters(args, book, fic_htmls, book_arrays):
    toc = []
    spine = ['nav']
    for item in fic_htmls:
        chapter = copy_chapter(args, item, book_arrays)

        book.add_item(chapter)
        toc.append(chapter)
        spine.append(chapter)

    return book, toc, spine

def copy_chapter(args, item, book_arrays):
    soup = BeautifulSoup(item.get_content(), 'html.parser')

    filename = item.get_name()
    heading = get_heading(soup, filename)
    innards = do_ellipses(args, item, book_arrays, soup)

    do_print(args, f"<<<<<<<<<<<<<<<<<<<< {heading} >>>>>>>>>>>>>>>>>>>>")

    chapter = epub.EpubHtml(title=heading, file_name=filename, lang='en')
    chapter.set_content(innards)
 

    return chapter


def do_ellipses(args, item, book_arrays, soup):
    # Given chapter soup and the book_arrays arrays, find all ellipses lines and switch to full quotes.
    text = item.get_content().decode('utf-8')
    
    lines = parse_xhtml(text)
    final = []

    chapter = determine_chapter(args, lines, book_arrays)

    prev = None

    for line in lines:
        m0 = re.search(r"[<]p\b", line)
        if m0 == None:
            final.append(line)
            continue


        # Check if this line contains an ellipsis.
        regex = "[ ]?[\\[]?([.][.][.]+|…+|([.] )([.] )([.] )+)[\\]]?[ ]?"
        m1 = re.search(regex, line)
        if m1 == None:
            final.append(line)
            continue

        if chapter == -1:
            final.append(line)
            continue

        tags = get_tags(line)
        sentence = clean_fragment(args, line, ["punc", "tags"])

        # Split sentence on ellipsis to get the verbatim fic text framing the gap.
        ellipsis_parts = re.split(regex, sentence)
        fic_pre = ellipsis_parts[0].strip() if ellipsis_parts else ""
        fic_post = ellipsis_parts[-1].strip() if len(ellipsis_parts) > 1 else ""

        do_print(args, "")
        do_print(args, "")
        do_print(args, "===")
        do_print(args, f"Current Chapter: {chapter}")
        tokens = get_fragments(args, sentence, regex)
        do_print(args, f"Tokens: {tokens}")
        instances, tokens, start_embedded, end_embedded = get_instances(args, tokens, book_arrays, chapter)
        do_print(args, f"Instances: {instances}")
        if no_instances(instances[0]) and no_instances(instances[-1]):
            do_print(args, f"Not Found: {sentence}")
            final.append(line)
            continue

        middle_parts, _, new_prev = assemble_line(args, book_arrays, instances, chapter, tokens, line, prev)
        if middle_parts is None:
            final.append(line)
            continue
        prev = new_prev

        rest_of_first, intervening, prefix_of_end = middle_parts

        if not start_embedded and not end_embedded:
            # Normal case: fic_pre and fic_post are book fragments, so the entire
            # assembled line is book text — bold it all.
            if not intervening:
                full = " ".join(p for p in [fic_pre, rest_of_first, prefix_of_end, fic_post] if p)
                assembled = [f"<b>{full}</b>" if full else ""]
            else:
                first_line = " ".join(p for p in [fic_pre, rest_of_first] if p)
                last_line = " ".join(p for p in [prefix_of_end, fic_post] if p)
                assembled = ([f"<b>{first_line}</b>"] + [f"<b>{l}</b>" for l in intervening]
                             + [f"<b>{last_line}</b>"])
        else:
            # Embedded case: fic_pre or fic_post contains non-book narrative text —
            # bold only the recovered book content, not the fic framing.
            if not intervening:
                book_part = " ".join(p for p in [rest_of_first, prefix_of_end] if p)
                parts = []
                if fic_pre:
                    parts.append(f"<b>{fic_pre}</b>" if not start_embedded else fic_pre)
                if book_part:
                    parts.append(f"<b>{book_part}</b>")
                if fic_post:
                    parts.append(f"<b>{fic_post}</b>" if not end_embedded else fic_post)
                assembled = [" ".join(parts)]
            else:
                first_pre = f"<b>{fic_pre}</b>" if (fic_pre and not start_embedded) else fic_pre
                first_book = f"<b>{rest_of_first}</b>" if rest_of_first else ""
                first_line = " ".join(p for p in [first_pre, first_book] if p)
                middle_lines = [f"<b>{l}</b>" for l in intervening]
                last_book = f"<b>{prefix_of_end}</b>" if prefix_of_end else ""
                last_post = f"<b>{fic_post}</b>" if (fic_post and not end_embedded) else fic_post
                last_line = " ".join(p for p in [last_book, last_post] if p)
                assembled = [first_line] + middle_lines + [last_line]

        do_print(args, f"FINAL: {assembled}")
        for p_line in assembled:
            full_line = tags[0] + p_line + tags[1]
            final.append(full_line)

    new_chapter = list_to_string(final).encode('utf-8')

    return new_chapter


def determine_chapter(args, lines, book_arrays):
    # Using given quotes, determine the most likely chapter and return it.

    chapters = {}
    prev = None

    for line in lines:
        # Exit early once one chapter is solidly in the lead.
        current_best = get_biggest_key(chapters)
        if current_best != -1 and chapters[current_best] >= 10:
            break

        m0 = re.search(r"[<]p\b", line)
        if m0 == None:
            continue

        # Check if this line contains an ellipsis.
        regex = "[ ]?[\\[]?([.][.][.]+|…+|([.] )([.] )([.] )+)[\\]]?[ ]?"
        m1 = re.search(regex, line)
        if m1 == None:
            continue

        sentence = clean_fragment(args, line, ["punc", "tags"])

        do_print(args, "")
        do_print(args, "")
        do_print(args, "---")
        tokens = get_fragments(args, sentence, regex)

        instances, tokens, *_ = get_instances(args, tokens, book_arrays, get_biggest_key(chapters))
        if no_instances(instances[0]) and no_instances(instances[-1]):
            do_print(args, f"Not Found: {sentence}")
            continue

        middle_parts, given_chapter, new_prev = assemble_line(args, book_arrays, instances, get_biggest_key(chapters), tokens, sentence, prev)
        if middle_parts is None:
            continue
        if given_chapter != -1:
            chapters = add_to_key(chapters, given_chapter)
        prev = new_prev

    return get_biggest_key(chapters)



def get_fragments(args, sentence, regex):
    """Do basic line cleaning, split into fragments by regex."""
    
    raw_tokens = re.split(regex, sentence)
    tokens = []
    for token in raw_tokens:
        if token == "":
            tokens.append("")
            continue
        elif token == None:
            continue
        elif not contains_alnum(token):
            continue

        # If there's only one word in the token, read it as empty.
        # There's not enough to go on.
        broken = token.split(" ")
        if len(broken) < 2:
            tokens.append("")
            continue

        tokens.append(clean_fragment(args, token, ["punc"]))

    return tokens



def contains_alnum(token):
    """Check if string contains alphanumeric characters."""
    for character in token:
        if character.isalnum():
            return True
    return False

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

def assemble_line(args, arrays, instances, chapter_index, tokens, initial_line, prev):
    final_lines = []

    start_instances = instances[0]
    finish_instances = instances[-1]
    middle_instances = instances[1:-1]

    start_pos, finish_pos = choose_instances(start_instances, finish_instances, middle_instances, chapter_index, prev)
    if start_pos == None and finish_pos == None:
        do_print(args, f"Not Quality: {initial_line}")
        do_print(args, "")
        return None, -1, None
    else:
        do_print(args, "---")

    if start_pos == None:
        chapter = finish_pos[0]
        start = finish_pos[1]
        finish = finish_pos[1]
    elif finish_pos == None: 
        chapter = start_pos[0]
        start = start_pos[1]
        finish = start_pos[1]
    else:
        chapter = start_pos[0]
        start = start_pos[1]
        finish = finish_pos[1]

    do_prev = False

    # Add context in cases where only finish_instances is given and the position of the quote isn't right at the start of the chapter.
    if start_pos == None and start >= 2:
        # prev = [chapter, line, word]
        finish_line_words = arrays[chapter][finish].split()
        _, finish_trim_idx = get_trim_parameters(args, finish_line_words, tokens[-1].split())
        if finish_trim_idx + 1 > 30:
            do_print(args, "Reason: End line is long enough to stand alone.")
        elif prev == None:
            start = start - 2
            do_print(args, "Reason: Prev is none.")
        elif chapter != prev[0]:
            start = start - 2
            do_print(args, "Reason: Prev is from different chapter.")
        elif finish < prev[1] or finish - prev[1] > 3:
            start = start - 2
            do_print(args, "Reason: Prev too far.")
        else:
            start = prev[1]
            do_prev = True


    do_print(args, f"Prev: {prev}")

    if start == finish:
        final_lines = [arrays[chapter][start]]
    else: 
        # TODO Here we make a manual limit for lengths of sections, in case an instance is chosen wildly wrong.
        # This will need to be removed for testing purposes to fix these issues.
        if finish - start > 10:
            start = finish - 2

        for line in arrays[chapter][start:finish + 1]:
            final_lines.append(line)

    do_print(args, f"TOKENS: {tokens}")
    do_print(args, f"PRE-TRIM: {final_lines}")
    if final_lines == []:
        do_print(args, "Aborted: empty token(s).")
        return None, -1, None
    rest_of_first, intervening, prefix_of_end, prev_pos = trim_lines(args, final_lines, tokens, [start_pos, finish_pos], prev, do_prev)
    do_print(args, f"POST-TRIM: {(rest_of_first, intervening, prefix_of_end)}")
    do_print(args, "")
    prev = [chapter, finish, prev_pos]

    return (rest_of_first, intervening, prefix_of_end), chapter, prev

def trim_lines(args, final_lines, tokens, positions, prev, use_prev):
    """Returns (rest_of_first, intervening, prefix_of_end, prev_pos).

    rest_of_first: book text after the start fragment on the first line.
    intervening:   middle book lines unchanged.
    prefix_of_end: book text before the end fragment on the last line.
    prev_pos:      word index of end of end fragment in the last line (for prev tracking).
    """
    do_print(args, f"Start Pos: {positions[0]}.")
    do_print(args, f"Finish Pos: {positions[1]}.")
    length = len(final_lines)

    start_fragment = tokens[0]
    finish_fragment = tokens[-1]
    frag_start_words = start_fragment.split(" ")
    frag_finish_words = finish_fragment.split(" ")

    complete_start_words = final_lines[0].split(" ")

    # Determine from_pos: first word of middle (= one past end of start fragment).
    if use_prev:
        if len(complete_start_words) > prev[2] + 2:
            from_pos = prev[2] + 1
        elif len(final_lines) > 1:
            final_lines.pop(0)
            length = len(final_lines)
            complete_start_words = final_lines[0].split(" ")
            from_pos = 0
        else:
            from_pos = 0
    elif positions[0] is None:
        from_pos = 0
    else:
        _, end_of_start = get_trim_parameters(args, complete_start_words, frag_start_words)
        from_pos = end_of_start + 1

    # Determine where end fragment starts in last line, and prev_pos.
    complete_finish_words = final_lines[length - 1].split(" ")
    if finish_fragment:
        start_of_end = get_end_start_pos(args, complete_finish_words, frag_finish_words)
        if start_of_end == len(complete_finish_words):
            start_of_end = None  # not found
    else:
        start_of_end = None

    if positions[1] is None:
        final_finishing_pos = len(complete_finish_words) - 1
    else:
        _, final_finishing_pos = get_trim_parameters(args, complete_finish_words, frag_finish_words)

    if length == 1:
        # Single book line: middle text sits between end of start fragment and start of end fragment.
        if start_of_end is not None:
            to_pos = start_of_end
        else:
            to_pos = len(complete_start_words)
        middle_words = complete_start_words[from_pos:to_pos]
        rest_of_first = " ".join(middle_words)
        prev_pos = final_finishing_pos + (from_pos - 1 if from_pos > 0 else 0)
        return rest_of_first, [], "", prev_pos
    else:
        rest_of_first = " ".join(complete_start_words[from_pos:])
        intervening = list(final_lines[1:length - 1])
        if start_of_end is not None:
            prefix_of_end = " ".join(complete_finish_words[:start_of_end])
        else:
            prefix_of_end = " ".join(complete_finish_words)
        prev_pos = final_finishing_pos
        return rest_of_first, intervening, prefix_of_end, prev_pos

def get_trim_parameters(args, complete_words, fragment_words):
    first_case = None

    # Iterate over words in the first line to get start_pos.
    first_word = clean_fragment(args, fragment_words[0], ["case"])
    for i, complete_word in enumerate(complete_words):
        clean_comp_word = clean_fragment(args, complete_word, ["case"])
        
        if clean_comp_word == first_word:
            if first_case == None:
                first_case = i
            positions = compare_fragment(args, complete_words, fragment_words, i)
            if positions != None:
                return positions  

    if first_case != None:
        return first_case, len(complete_words) - 1
    else:
        return 0, len(complete_words) - 1

def get_end_start_pos(args, complete_words, fragment_words):
    """Find where fragment_words starts in complete_words using total-mode comparison.
    Returns the index into complete_words, or len(complete_words) if not found.

    Operates on the whole line rather than word-by-word so that em-dash compounds
    like 'sword—Mr.' split into two tokens instead of merging to 'swordMr'."""
    # Clean each fragment word; a single fic word may expand to multiple tokens (e.g. after '--').
    clean_frag_tokens = []
    for fw in fragment_words:
        clean_frag_tokens.extend(clean_fragment(args, fw, ["total"]).split())
    clean_frag_tokens = [w for w in clean_frag_tokens if w]
    if not clean_frag_tokens:
        return len(complete_words)

    # Clean the whole book line as one string so em-dash compounds split correctly.
    clean_line_tokens = clean_fragment(args, " ".join(complete_words), ["total"]).split()

    # Find the fragment token sequence in the line tokens.
    # The last fragment token is matched as a prefix to handle truncated possessives
    # (e.g. fic "Kronos'" cleans to "kronos"; book "Kronos's" cleans to "kronoss") and
    # cut-off words ("toward" vs "towards", "was" vs "wasn't").
    first_token = clean_frag_tokens[0]
    last_idx = len(clean_frag_tokens) - 1
    match_pos = None
    for i, token in enumerate(clean_line_tokens):
        if token != first_token:
            continue
        match = True
        for j in range(len(clean_frag_tokens)):
            if i + j >= len(clean_line_tokens):
                match = False
                break
            line_token = clean_line_tokens[i + j]
            frag_token = clean_frag_tokens[j]
            if j == last_idx:
                if not line_token.startswith(frag_token):
                    match = False
            elif line_token != frag_token:
                match = False
                break
        if match:
            match_pos = i
            break

    if match_pos is None:
        return len(complete_words)

    # Map the clean-token position back to an original word index.
    token_count = 0
    for k, orig_word in enumerate(complete_words):
        n_toks = len(clean_fragment(args, orig_word, ["total"]).split())
        if token_count + n_toks > match_pos:
            return k
        token_count += n_toks
    return len(complete_words)

# TODO get this to skip empty strings that are just punctuation in our comparisons, in order to eliminate uneven punctuation cases.
# Alternatively, just have an index j for the comp index and only increment it when
# a comparison occurs between freq and comp (or if the comp string is empty).
def compare_fragment(args, complete, fragment, starting_pos):
    # Here, complete and fragment are the lists.
    for i, fragment_word in enumerate(fragment):
        clean_frag_word = clean_fragment(args, fragment_word, ["case"])

        if len(complete) <= starting_pos + i:
            return None
        clean_comp_word = clean_fragment(args, complete[starting_pos + i], ["case"])


        if clean_frag_word != clean_comp_word:
            return None

    """
    # Non-functional skip empty strings code.
    j = starting_pos
    for i, fragment_word in enumerate(fragment):
        clean_frag_word = clean_fragment(args, fragment_word, ["total"])
        if clean_frag_word == "":
            continue

        word_found = False
        while word_found == False:
            if len(complete) <= starting_pos + j:
                return None
            clean_comp_word = clean_fragment(args, complete[starting_pos + j], ["total"])

            if clean_comp_word == "":
                j += 1
            else:
                word_found = True

        if clean_frag_word != clean_comp_word:
            return None
    """




    return starting_pos, starting_pos + len(fragment) - 1


def filter_by_middle(start_instances, finish_instances, middle_instances):
    """Filter (start, finish) pairs to those with at least one middle instance between them.
    Falls back to unfiltered if no pairs survive."""
    active_middles = [m for m in middle_instances if m]
    if not active_middles:
        return start_instances, finish_instances

    good_starts = set()
    good_finishes = set()

    for start in start_instances:
        for finish in finish_instances:
            if start[0] != finish[0]:
                continue
            chapter = start[0]
            start_line = start[1]
            finish_line = finish[1]
            valid = True
            for mid_list in active_middles:
                chapter_mids = [m for m in mid_list if m[0] == chapter]
                if not chapter_mids:
                    continue
                if not any(start_line <= m[1] <= finish_line for m in chapter_mids):
                    valid = False
                    break
            if valid:
                good_starts.add(start)
                good_finishes.add(finish)

    if not good_starts:
        return start_instances, finish_instances

    return sorted(good_starts), sorted(good_finishes)


def choose_instances(start_instances, finish_instances, middle_instances, chapter_index, prev):
    # Check if the instances are in the correct chapter.
    start_instances = find_chapter_indexes(start_instances, chapter_index)
    finish_instances = find_chapter_indexes(finish_instances, chapter_index)

    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    elif no_instances(start_instances):
        start_instances, finish_instances = choose_by_prev(start_instances, finish_instances, chapter_index, prev)
    elif no_instances(finish_instances):
        pass
    else:
        # Narrow down options: must have a start and end fragment in the same chapter.
        start_instances, finish_instances = find_common_chapters(start_instances, finish_instances)

        # Use middle fragments to filter ambiguous (start, finish) pairs.
        start_instances, finish_instances = filter_by_middle(start_instances, finish_instances, middle_instances)

        # Narrow our options by choosing start and finish instances by proximity.
        start_instances, finish_instances = choose_by_proximity(start_instances, finish_instances)

        start_instances, finish_instances = choose_by_prev(start_instances, finish_instances, chapter_index, prev)

    # Now choose first index of what's left.
    if no_instances(start_instances) and no_instances(finish_instances):
        return None, None
    elif no_instances(start_instances):
        # Just consider finish instances for the entire thing.
        start_pos = None
        finish_pos = finish_instances[0]
    elif no_instances(finish_instances):
        start_pos = start_instances[0]
        finish_pos = None
    else:
        start_pos = start_instances[0]
        finish_pos = finish_instances[0]

    return start_pos, finish_pos

def choose_by_prev(start_instances, finish_instances, chapter_index, prev):
    # Check prev validity.
    if prev == None or chapter_index != prev[0]:
        return start_instances, finish_instances
    
    # So prev and start/finish instances are all in the same chapter, so we can disregard that.
    if len(start_instances) > 0:
        chapter_number = start_instances[0][0]
    else:
        chapter_number = finish_instances[0][0]

    start_options = get_line_numbers(start_instances)
    finish_options = get_line_numbers(finish_instances)

    if len(start_options) > 0:
        # Choose the closest start_instance to prev.
        start_index = find_closest_number(prev[1], start_options)
        if start_index == None:
            return start_instances, finish_instances
        
        start_instances = rebuild_instances(chapter_number, [start_index])

        # If there is a start instance, choose the closest finish_instance to start.
        finish_index = find_closest_number(start_index, finish_options)
        if finish_index == None:
            return start_instances, finish_instances
        else:
            finish_instances = rebuild_instances(chapter_number, [finish_index])
            return start_instances, finish_instances
    else:
        # If not, choose the closest finish_instance to prev.
        finish_index = find_closest_number(prev[1], finish_options)
        if finish_index == None:
            return start_instances, finish_instances
        else:
            finish_instances = rebuild_instances(chapter_number, [finish_index])
            return start_instances, finish_instances




def find_closest_number(target, options):
    """Find the closest number from the list options that is higher than target."""
    closest = None
    closest_diff = None

    for number in options:
        if number < target:
            continue
        else:
            # Number is greater than or equal to target.
            diff = number - target
            # We want the option with the smallest possible difference.
            if closest == None or diff < closest_diff:
                closest = number
                closest_diff = diff

    return closest

# TODO Change this to consider all potential end options and somehow choose best one?
# Right now, only considering first available finishing option.
def choose_by_proximity(start_instances, finish_instances):
    if (no_instances(start_instances) or no_instances(finish_instances)):
        return start_instances, finish_instances

    chapter_number = start_instances[0][0]

    start_options = get_line_numbers(start_instances)
    finish_options = get_line_numbers(finish_instances)

    target = finish_options[0]
    closest = None
    closest_diff = None

    for number in start_options:
        if number > target:
            continue
        else:
            # Number is less than or equal to target.
            diff = target - number
            # We want the option with the smallest possible difference.
            if closest == None or diff < closest_diff:
                closest = number
                closest_diff = diff

    if closest == None:
        closest = target

    start_instances = rebuild_instances(chapter_number, [closest])
    finish_instances = rebuild_instances(chapter_number, [target])
        
    return start_instances, finish_instances



def rebuild_instances(chapter, options):
    instances = []
    for option in options:
        instances.append((chapter, option))
    
    return instances

def get_line_numbers(instances):
    options = []
    for instance in instances:
        options.append(instance[1])
    
    return options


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
            if start[0] == finish[0]:
                # These two share a chapter.
                good_starts.append(start)
                good_finishes.append(finish)
    
    return sorted(set(good_starts)), sorted(set(good_finishes))

def get_instances(args, tokens, book_arrays, preferred_chapter=None):
    instances = []
    effective_tokens = list(tokens)
    start_embedded = False
    end_embedded = False
    for i, token in enumerate(tokens):
        if token != "":
            insts = lookup_fragments(args, token, book_arrays, preferred_chapter)
            if not insts and (i == 0 or i == len(tokens) - 1):
                # Embedded case: non-book text on the outer edge of the fragment.
                # Grow sub-fragments outward from the ellipsis end; first failure marks
                # the boundary, so use the last successful match.
                # Start: take last-N words. End: take first-N words.
                # Update effective_tokens for both so trim finds the correct book position.
                is_start = (i == 0)
                words = token.split()
                last_insts, last_sub = [], None
                for n in range(2, len(words)):
                    sub = " ".join(words[-n:] if is_start else words[:n])
                    candidate = lookup_fragments(args, sub, book_arrays, preferred_chapter)
                    if candidate:
                        last_insts, last_sub = candidate, sub
                    else:
                        break
                if last_insts:
                    insts = last_insts
                    effective_tokens[i] = last_sub
                    if is_start:
                        start_embedded = True
                    else:
                        end_embedded = True
            instances.append(insts)
        else:
            instances.append([])
    return instances, effective_tokens, start_embedded, end_embedded

def list_to_string(lines):
    string = ""

    for line in lines:
        string = string + line

    return string

# From a line, get the start and end tags.
def get_tags(line):
    tags = re.findall("[<][^<>]+[>]", line, re.DOTALL)
  
    found = False
    index = 0
    while not found:
        if index >= len(tags):
            raise ValueError(f"get_tags received a non-paragraph line: {line}")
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
