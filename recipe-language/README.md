# Recipe language identification — 22 Nov 2026

PO 22 Nov: "the work is to determine if the recipe is in english … start with non EN words to already lower the
workload. assess by recipe, then by domain. which recipes can we flag for non EN language (justify) and which
domains (need 100% non EN for the domain flag). the language identification needs to be a repeatable process for
any and all recipe data ingested in future."

Python, read-only. No database is written. The stored `language` is not changed.

## Files

| File | What it is |
|---|---|
| `recipe_language_id.py` | The process. `assess(name, lines, method, stored, lex, ft)` reads one recipe; `main` runs every recipe in `state/phase5.db` |
| `lexicon.py` | Units, function and preparation words, accents, scripts, per language |
| `food_words.csv` | 3,562 non-English food words with language, from the 21 Nov word review (`ingredient-cleanup/capture-v3/lists-20NOV2026/final-to-classify-R14b/word-review/CC-non_en_words-21NOV2026.csv`, English dictionary words left out) |
| `test_recipe_language_id.py` | Line and recipe cases, including every defect found while reading the output |
| `inspect_domain.py` | Every recipe of named domains with verdict and basis, for checking a domain by reading it |
| `out-22NOV2026/` | The 22 Nov run (below) |

Run (about 7 minutes):

    venv/bin/python -I recipe-language/test_recipe_language_id.py
    venv/bin/python -I recipe-language/recipe_language_id.py recipe-language/out-22NOV2026
    venv/bin/python -I recipe-language/inspect_domain.py OUT.csv DOMAIN [DOMAIN ...]

Inputs: `state/phase5.db` recipes (name, ingredient lines, stored language); `state/phase4.db` `page.ld_instructions`
(method text, read only for recipes past step 1); `input/lid.176.bin` (fastText language model);
`/usr/share/dict/words`. For new data, `assess` takes the name, lines and method of a recipe from any source.

## Method

The checks the PO listed, and what stands for each:

| PO check | In the code | Weight |
|---|---|---|
| a. measurements | units per language (`EN_UNITS`, `CASED_UNITS` such as `EL`/`TL`, `FOREIGN_UNITS`, French spoon patterns `c. à s.`, `c.c.`) | 1.5 |
| b. foods | reviewed non-English food words (`food_words.csv`); English dictionary word | 0.5; 0.25 |
| c. script | non-Latin letters are most of the line → that script's language | 3 |
| d. whole string | function and preparation words (`EN_WORDS`, `FOREIGN_WORDS`), elisions `d'` `l'`, accents; fastText on the whole ingredient text and on the method text | 1; 1; 0.25 |
| e. one language? | line languages counted per recipe | — |

Text inside brackets counts half (it often holds a second unit or a gloss: `(2 lb)`, `(red chili powder)`).
A word that is also an English recipe word (`pour`, `per`, `sale`, `in`, `of`, `sachet`) is in no foreign list.

**Line.** The highest-scoring language, when its score is at least 1 and at least 1.5 times the next. Otherwise the
line has no clear language. A food word alone (0.5) never decides a line: "200 g Gruyère" has no language,
"1 tsp lanka guro (red chili powder)" is English.

**Step 1, screen.** A recipe is read in full when: its stored language is not `en`; a line or its name scores a
non-English language above English; half its lines hold no English word; or fastText reads name + lines as another
language at 0.5 or more. Every other recipe is English, basis `no non-English signal`.

**Step 2, recipe.** Verdict and the basis written with it:

- `non-EN` — at least 2 lines and 30% of lines have a clear language, 70% of those are one non-English language, and
  the method text is not English (≥ 0.8). Or, with too few decided lines: the decided lines are one language and a
  whole text agrees (≥ 0.6); or no English line and the method reads another language (≥ 0.8); or no English word
  in lines or name and fastText's top reading of the ingredient text matches the decided lines.
- `mixed` — English lines and non-English lines (2 or more of each) in one recipe; or the lines are one language and
  the method another.
- `en` — the same rules with English.
- `undecided` — none of the above. Mostly lines made only of food or brand names.

**Step 3, domain.** `non-EN 100%: flag domain` only when every recipe of the domain is `non-EN`.
`dual: flag per recipe` when the domain has both non-EN and English recipes.

## Result, 22 Nov run (`out-22NOV2026/summary.csv`)

| | Recipes |
|---|---|
| English, no non-English signal (step 1) | 761,243 |
| Read in full (step 2) | 33,638 |
| English | 779,822 |
| non-EN (`recipes-non-en.csv`) | 14,095, of which 2,112 stored as `en` |
| mixed (`recipes-mixed.csv`) | 421 |
| undecided (`recipes-undecided.csv`) | 543 |
| English, stored as another language (`recipes-en-stored-other.csv`) | 1,766 (1,760 of them `mykitchendiaries.com`, stored `hi`) |

Domains (`domains.csv`, 172 rows; a domain is listed when it has a non-EN or mixed recipe):

| Domain flag | Domains |
|---|---|
| non-EN 100%: flag domain | 44; 42 already in `phase5/non_en_domains.py` `DOMAIN_LANGUAGE`; new: `rezepte-sammlung.net` (de), `diredonna.it` (it) |
| non-EN, rest mixed or undecided: not 100% | 26; not in `DOMAIN_LANGUAGE`: creatable.de, nestleprofessional-latam.com, bbqin.de, kuechencottage.de, gartensmutje.de, freudeamkochen.at, bamamanjam.com |
| dual: flag per recipe | 77; none in `DOMAIN_LANGUAGE` |
| English with mixed recipes | 25 |

`globaltableadventure.com` is not in `domains.csv`: every recipe reads English.

## Checks made on the output

Read by sample: 30 random non-EN recipes stored as `en` (30 correct, including Māori on edmondscooking.co.nz);
12 recipes decided by the no-English-line rules (12 correct); 15 mixed; 12 undecided; every recipe of 14 domains with
a single English or non-English recipe (`inspect_domain.py`). Defects found that way, fixed, and kept as tests:

- `c` was an English unit: `c.c.`, `c à table` (French spoons) read as cups.
- `sachet` was French only: "2 sachets of gelatine" read French. `ts` was Norwegian only: "2 ts dark soy sauce".
- `d’ailes` was one token; `(2 lb)` in Canadian French lines counted in full.
- One English line out of four decided a recipe (gartensmutje.de Moscow Mule).
- The screen ignored the recipe name and the whole text: German and Spanish recipes passed as English
  (gaumenfreundin.de, alimentos.plus, cuk-it.com).
- Domains with no English recipe were labelled dual because of mixed recipes (German lines with English product
  names, bbqin.de).

## Open

- The result is files only. Writing the language to `state/phase5.db`, the loader (`language_for`) and the
  per-recipe flag for dual domains are not built.
- The 26 domains one step short of 100% hold 90 mixed or undecided recipes; reading those settles each domain.
- The lexicon covers about 20 Latin-script languages. Another Latin-script language is caught only by fastText or
  `food_words.csv` (Māori was). Malay and Indonesian share most words; the run may name either.
- `mixed` holds English recipes with foreign product names (foodism.co.uk "Italicus Rosolio di Bergamotto") beside
  real bilingual recipes.


## 26 Nov: marking recipes and the shared unit table

- `mark_non_en_language.py`: writes the read language onto the recipes stored `en` that are clearly not English, from
  three sources (`out-22NOV2026/recipes-non-en.csv`, the 63-site list `phase5/non_en_domains.py`,
  `out-22NOV2026/url-language-recipes.csv` where URL and text agree). Dry run by default (2,123 planned, 1 conflict,
  `out-26NOV2026-mark/`); `--write` (database write, PO go) logs every change and has `--rollback`. Tests:
  `test_mark_non_en_language.py`.
- The unit words of `lexicon.py` (`EN_UNITS`, `FOREIGN_UNITS`, `CASED_UNITS`) now come from the one shared unit table,
  `phase5/units.py` (each word with its standard unit, languages and readers; same lists, checked by
  `phase5/test_units.py`). The table as CSV: `units-table-26NOV2026.csv`.
