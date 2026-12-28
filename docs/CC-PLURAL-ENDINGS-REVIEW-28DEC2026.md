# ‼️ REMOVE IN v1: plural endings taken off food words: why the code is there

28 December 2026, for the PO. Backlog: #687. **‼️ PO, 28 December: get rid of it in v1.**

**PO, 28 December:** "this is absolutely not what we want, ever", "there are plurals IN THE MASTERS FOR THIS", "this has been rejected every time claude has proposed it".

## Answer

The code was written by Claude on 19 August and copied by Claude three times after that: on 20 October, 12 December and 14 December. The PO rejected treating plural and singular as one food on 3 November. On 9 November one piece of code that did this was removed, in `phase5/food_search.py`. The other places were not searched for and not removed. The two copies of December were made after the rejection.

The comments in the code say "for matching only" and "PO 25-SEP", and so it passed as approved. The ruling of 25 September says that a stored food keeps the recipe's words. It does not approve shortening words for a comparison.

## What happened, by date

- **19 August.** The PO asked: "ensure single and plural are handled across the DB". Claude answered that by cutting the endings off words (`fold` in `phase3/ingredient_dict.py`, commit `0e1e4011e`). The commit message says the PO ruled this. The recorded words of the PO ask for both forms to be handled; they do not name this method.
- **24 September.** A second version, `singular` and `base`, in `phase4/foodname.py` (commit `5292a39bd`).
- **25 September.** PO: stored food is exactly the recipe's words, no plural to singular. A reference table of singular and plural forms is wanted, for lookup only.
- **20 October.** Both versions copied into `phase5/` (`phrase_scan.py`, commit `7b4fc63bb`; `foodname.py`, commit `83922b21a`).
- **3 November.** The merge of singular and plural foods was built, and withdrawn on the PO's word: `egg` and `eggs` both stay (commit `20e912a3c`).
- **9 November.** PO: "loop that still runs in load_vocab must be deleted … all the invented words need to be forever not in the pipleine". The loop was removed (commits `90aff1f63`, `ea2e8a9d3`). `phrase_scan.py` and `foodname.py` stayed.
- **12 November.** PO: "keep eggs and egg dont map plural to singular".
- **17 November.** PO: "not sure we will plural fold as the last time we did that we ended up with hallucinated plurals. the masters and food.csv keep both."
- **19 November.** The capture got its own case, `yield_master`: `zest of 2 lemons` looks for the master row `lemon zest`, and gets there by cutting the `s` off `lemons`. The PO had asked for the result `lemon zest`, and for "NOT A GLOBAL RULE THAT WILL SCREW US UP". No PO approval of the cutting was found.
- **9 December.** PO: `PLURALS.csv` is not connected. `phase5/helper_lists.py` records "likely delete with foodname fold later". That removal was not done, and no backlog item for it was found.
- **12 and 14 December.** The code was copied again, as `phrase_scan_v14.py`, `phrase_scan_v15.py` and `foodname_v15.py` (commits `df5e6129a`, `46f20cade`).
- **14 December.** In the word list review the PO ruled on `TYPO`, two words that this code gets wrong (`cheeses`, `pierogies`): keep them in code, do not read the whole `PLURALS.csv`. That ruling is about the two words.
- **20 December.** Claude proposed it again in #636: treat singular and plural alike in the amount reader.
- **28 December.** Claude defended it in chat for `pea pods` and `peas pod`. That answer was wrong: both are rows in the masters, and each can be found as printed.

## Where it is in the code in use

The programs were found by reading the code. Which program opens which file was checked with the file list of the sample run of 28 December, `work/v0.1-trace/check-review-files.csv`. A file that is opened is not proof that every function in it ran.

- **Load, first reading of the amount:** `phase5/phrase_scan.py` (`norm`, `fold`) and `phase5/foodname.py` (`base`, `singular`), used by `phase5/ingredient_lines_v2.py` and `phase5/lines.py`.
- **Line writer:** `phase5/phrase_scan_v15.py` and `phase5/foodname_v15.py`, used by `phase5/ingredient_lines_v15.py`, `phase5/lines_v15.py`, `phase5/line_rules_v15.py` and `phase5/rule_score_v15.py`.
- **Capture:** `yield_master` in `recipes/capture.py`, only for zest, juice, rind and peel. The capture's normal food lookup does not shorten words.
- **Raw flag:** `word_re` and `title_word` in `recipes/raw_flag.py`. They cut the ending off a food word to find it in the method text and in the title. Found on 28 December during the move of the raw flag.
- **Template step:** `phase4/foodname.py`, used by `phase4/lines.py` and `phase4/extract_all.py`. The method check `listed` in `phase4/cc-templates/checks.py` accepts singular or plural.
- **Language check:** `fold` in `phase3/recipe_lang.py`, and `fold` in `phase3/ingredient_dict.py`. These compare words to recognise a language or a food page.

Units are a separate matter: `UNITS.csv` holds both forms. For a unit that is not in its list, `std_unit` in `phase5/units.py` also cuts the final `s`.

## What it does to recipes

- **Shown:** different foods become the same text. `ladies fingers` (okra, `VEGGIES.csv`) and `lady's fingers` (biscuit, `JUNK.csv`) both become `lady finger`. For 11 texts chance decides which form is kept: `docs/results/food-list-order.csv`, made by `tools/food_list_order.py` (#686).
- **Not measured:** how many recipe lines change when the code is removed. The stored food and its class come from the capture, so mostly amounts and units would be affected. That is an inference from reading the code. A sample run without the shortening settles it.

## What removing it means

Words are compared as printed with the rows of the masters. A form that is not in the masters is not found, and goes on a list for the PO. One is known: `thyme sprigs` is in `HERBS.csv`, `thyme sprig` is not (#636).

v0.1 keeps it, so that its results stay equal to the baseline. ‼️ It is removed in v1 (PO, 28 December). The main functions in `phase5/` and `recipes/capture.py` carry the mark `‼️ REMOVE IN v1 (#687)`. The files in `phase4/` and `phase3/` do not: a change in those of the template step, even a comment, makes every template page be processed again.
