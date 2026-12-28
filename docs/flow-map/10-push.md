# 10 Push of recipes

Recipes stored in `state/phase5.db` go in. The recipes that pass every test below are sent to the online recipe database (Supabase), with letters of non-Latin scripts removed; the others are listed as held, with a reason. `venv/bin/python -m phase5.push_loop` sends batches until none is waiting; `venv/bin/python -m phase5.push_supabase` sends one batch. `phase5/catalogue_loop.py` (18DEC) also starts batches, on a schedule.

Read from the code; examples from work/flow-map/examples/ready.csv.

## Chart

One recipe. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["One recipe in state/phase5.db"]) --> B{"Already sent to this database, or rejected by it? (ready, phase5/push_supabase.py (19DEC))"}
    B -->|yes| BX["Left out"]:::stop
    B -->|no| C{"Is there an ingredient line?"}
    C -->|no| X["Held, with the reason"]:::stop
    C -->|yes| D{"Name, a line or a food empty without non-Latin letters? (empty_after_strip, phase5/push_supabase.py (19DEC))"}
    D -->|yes| X
    D -->|no| E{"Is the language English?"}
    E -->|no| X
    E -->|yes| F{"Have the lines been counted by the line writer?"}
    F -->|no| X
    F -->|yes| G{"More than 30 percent heading lines? (heading_overload, phase5/line_state_v15.py (15DEC))"}
    G -->|yes| X
    G -->|no| H{"Is every line approved?"}
    H -->|no| X
    H -->|yes| R(["Ready"])
    R --> P["Taken into a batch, in turn from each site (pick, phase5/push_supabase.py (19DEC))"]
    P --> S["Non-Latin letters are removed (strip_stage, phase5/push_supabase.py (19DEC))"]
    S --> O{"Is the address already online? (main, phase5/push_supabase.py (19DEC))"}
    O -->|yes| OX["Skipped; the online recipe is not updated"]:::stop
    O -->|no| I{"Does the online database accept the recipe?"}
    I -->|no| IX["Rejected; stays out until a person clears it"]:::stop
    I -->|yes| K(["Recipe is online"])
    B -. "looked up in" .-> Q1[("state/phase5.db, tables pushed and push_dead")]:::db
    X -.-> Q2[("held-back-for-cleaning.csv in reports/phase5/, one folder per batch")]:::db
    IX -.-> Q3[("state/phase5.db, table push_dead")]:::db
    OX -.-> Q4[("state/phase5.db, table pushed")]:::db
    K -.-> Q4
    K -.-> Q5[("online: public.recipes and public.recipe_processing")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## Order

1. The target (the online database) is read from the connection settings.
2. The loop counts the recipes waiting for that target and stops when there are none.
3. The recipes already sent to that target, or rejected by it, are left out.
4. Every other recipe is tested in this order: empty ingredient list, text empty after the strip, language, not yet valued, heading share, lines not approved. The first test that applies gives the reason it is held.
5. The recipes that pass are cut to the batch size, taken in turn from each site.
6. The held recipes are written to a list with their reason.
7. The chosen recipes are exported with the fields that are sent.
8. Letters of non-Latin scripts are removed from every exported value.
9. Each recipe is inserted online, unless its address is already there; a recipe the online database refuses is logged as rejected.
10. The result of each recipe is recorded, so that it is not picked again for that target.
11. The loop starts the next batch, or stops when the batch was empty, wholly rejected, or failed.

## Rules

### A recipe already sent or rejected is left out

- An address recorded in `pushed` (inserted, or already online) or in `push_dead` (rejected) for this target is skipped. It is neither ready nor held. The record is per target: the same address is still tested for another target.
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: no ruling found
- Example: test `test_pushed_and_push_dead_excluded_for_their_target_only` in `phase5/test_push_ledger.py` (18DEC): of three recipes, one sent and one rejected, only the third is ready.

### An empty ingredient list is held

- A recipe with no ingredient line is held as "empty ingredient list". The online table also refuses such a recipe.
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: no ruling found
- Example: test `test_empty_ingredient_list_held_two_clean_returned` in `phase5/test_push_ledger.py` (18DEC).

### A text that would be empty without non-Latin letters is held

- The test runs only when some value of the recipe holds a letter of a non-Latin script. The recipe is held when, after the strip, its name, a printed ingredient line or a food is empty. For a line with several foods, each food must have a text; for a line with one food, a missing food is accepted.
- Code: `phase5/push_supabase.py:empty_after_strip:134` (19DEC), `phase5/push_supabase.py:non_latin:97` (19DEC)
- Ruling: no ruling found
- Example: in `work/flow-map/examples/ready.csv`, `https://reciup.com/recipe/view/100462` is held as "non-Latin letters: recipe_name empty after the strip".

### Only English recipes pass

- A recipe whose language is not `en`, or is empty, is held as "language is not en".
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: no ruling found
- Example: test `test_ready_does_not_hold_on_empty_is_raw_and_holds_other_languages` in `phase5/test_push_ledger.py` (18DEC): a recipe marked `fr` is held.

### A recipe whose lines are not yet counted is held

- When the total of lines is empty, the step that writes the line results has not run on the recipe. It is held as "not yet valued (Stage 7 lines_total empty)".
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: no ruling found
- Example: test `test_ready_stage7_holds` in `phase5/test_push_ledger.py` (18DEC).

### Too many heading lines holds the recipe

- The lines read as headings are divided by all lines. Above 0.30 the recipe is held as "heading share > 0.30"; exactly 0.30 passes. When the stored heading count is empty, it is counted again from the lines.
- Code: `phase5/line_state_v15.py:heading_overload:25` (15DEC), `phase5/line_state_v15.py:heading_lines:21` (15DEC)
- Ruling: "15 Dec (PO, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.3)": "push holds those recipes".
- Example: in `work/flow-map/examples/ready.csv`, `https://www.simplydesigning.net/crispy-chicken-wrap/` is held for this reason. The tests in `phase5/test_push_ledger.py` (18DEC) have 3 headings in 10 lines passing and 4 in 10 held.

### Every ingredient line must be approved

- The number of approved lines must equal the number of all lines. One unknown, rejected or pending line, or a missing count, holds the recipe as "not every ingredient line approved".
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: PO 20-OCT, "we dont load what is not clean"; PO 18 Dec, CURSOR-SUPABASE-PUSH-v2-18DEC2026.md P3, P5.
- Example: test `test_ready_every_line_approved` in `phase5/test_push_ledger.py` (18DEC): 3 approved lines of 4 is held.

### A missing amount or an empty raw flag does not hold a recipe

- Neither is tested. The count of lines whose amount or food was not read when the page was loaded (`unread`) is also not tested once the lines are counted; it is tested only in a database made before those counts existed.
- Code: `phase5/push_supabase.py:ready:171` (19DEC)
- Ruling: P5-R61 for the missing amount; C4 for the raw flag; P5 of CURSOR-SUPABASE-PUSH-v2-18DEC2026.md for `unread`.
- Example: test `test_ready_every_line_approved` in `phase5/test_push_ledger.py` (18DEC): 4 approved lines of 4 with 2 unread passes.

### A limited batch takes recipes in turn from each site

- With a limit, one recipe is taken from each site in alphabetical order, then a second from each, until the limit. Within a site the order is the address. `push_loop` uses 20,000 per batch; `push_supabase` has no limit unless one is given. Sites can be named to push only those.
- Code: `phase5/push_supabase.py:pick:228` (19DEC), `phase5/push_supabase.py:every_domain:349` (19DEC)
- Ruling: no ruling found
- Example: none yet

### Non-Latin letters are removed from every value sent

- Letters of Greek, Cyrillic, Hebrew, Arabic, Indic scripts, Thai, Korean, Japanese and Chinese are removed, with Chinese and Japanese punctuation and full-width characters. This applies to every text field, including addresses and picture links. `state/phase5.db` keeps the text as scraped.
- Accented Latin letters, such as those in "zhīmajiàng", stay.
- Code: `phase5/push_supabase.py:strip:112` (19DEC), `phase5/push_supabase.py:strip_stage:146` (19DEC)
- Ruling: PO 21-OCT, "we want to have the recipes but stripped of non latin characters"; PO 20-OCT, "no non latin characters ... pushed to supabase".
- Example: the text of `strip` in `phase5/push_supabase.py` (19DEC): "Mapo Tofu (麻婆豆腐)" becomes "Mapo Tofu".

### Brackets and marks around removed letters are tidied

- A bracket that held only removed letters disappears. A bracket with other text keeps that text, without the separators left at its edges. Spaces before a comma or closing bracket, and dashes or commas left at the start or end of the value, are removed.
- Only a value that holds a removed character is tidied.
- Code: `phase5/push_supabase.py:strip:112` (19DEC)
- Ruling: no ruling found
- Example: the text of `strip` in `phase5/push_supabase.py` (19DEC): "(芝麻酱, zhīmajiàng)" becomes "(zhīmajiàng)".

### A removed character between two numbers becomes a hyphen

- When the removed character stands directly between digits or fractions, a hyphen replaces it, so a range stays a range.
- Code: `phase5/push_supabase.py:strip:112` (19DEC)
- Ruling: no ruling found
- Example: the text of `strip` in `phase5/push_supabase.py` (19DEC): "2½౼2¾" becomes "2½-2¾".

### Some stored fields are not sent

- `global_avoid` is left out, so the online default applies. The counts of all, approved, unknown and rejected lines are sent, with the time they were written; the heading and pending counts are not.
- Code: `phase5/export.py:main:44` (18DEC), `phase5/export.py:typed:30` (18DEC)
- Ruling: PO 26 Nov, "the counts are kept; accepted_share and has_rejected are dropped". No ruling is cited for `global_avoid`.
- Example: test `test_export_row_leaves_global_avoid_to_the_supabase_default` in `phase5/test_push_ledger.py` (18DEC).

### An address already online is not sent again

- If the address is in the online table, the recipe is logged as "skipped: url already loaded". The online recipe is not updated. This is the only duplicate test in the push, and it compares the whole address after the strip.
- Code: `phase5/push_supabase.py:main:314` (19DEC)
- Ruling: no ruling found
- Example: none yet

### A recipe and its processing record are inserted together or not at all

- When the online database refuses either one, neither is stored, the error is logged as "rejected", and the batch goes on with the next recipe.
- Code: `phase5/push_supabase.py:main:314` (19DEC)
- Ruling: no ruling found
- Example: none yet

### A rejected recipe stays out until a person clears it

- Rejected addresses go to `push_dead`; inserted and skipped addresses go to `pushed`. No code in the push removes a row from either.
- Code: `phase5/push_supabase.py:record:286` (19DEC), `phase5/push_supabase.py:ledger:156` (19DEC)
- Ruling: no ruling found
- Example: test `test_record_puts_rejects_in_push_dead_not_pushed` in `phase5/test_push_ledger.py` (18DEC).

### The results of an interrupted batch are recorded later

- A batch folder with a push log but no summary is a batch that stopped before its results were recorded. Its log is recorded then. Only `catalogue_loop` calls this; `push_loop` and `push_supabase` do not.
- Code: `phase5/push_supabase.py:repair_ledger:297` (19DEC), `phase5/catalogue_loop.py:cycle:118` (18DEC)
- Ruling: no ruling found
- Example: test `test_repair_ledger_records_every_folder_without_summary_once` in `phase5/test_push_ledger.py` (18DEC).

### The loop stops on an empty, wholly rejected or failed batch

- Some rejected recipes do not stop the loop, and a batch of only skipped recipes counts as progress. It stops when nothing is waiting, when the batch was empty while recipes were waiting, when every recipe was rejected, or when the database program fails.
- Code: `phase5/push_loop.py:after_batch:36` (22OCT), `phase5/push_loop.py:ship:48` (22OCT), `phase5/push_loop.py:main:61` (22OCT), `phase5/push_loop.py:waiting_count:30` (22OCT)
- Ruling: no ruling found
- Example: tests `test_after_batch` and `test_all_rejected_batch_stops` in `phase5/test_push_loop.py` (22OCT).

## Points to check

- `docs/results/non-latin-stripped-values.csv`, named below, is on disk only; it is too large for git.
- The strip changes web addresses. In `docs/results/links-changed-by-push.csv` (21DEC), one recipe address on miakouppa.com ends in Greek words; `docs/results/non-latin-stripped-values.csv` gives the address after the strip as `https://miakouppa.com/fasolatha-with-tomato`. The result is recorded under the changed address, so the original address is still counted as waiting.
- The strip changes picture links the same way. The same file lists 107 recipes with a changed picture link.
- A full-width opening bracket is removed while its ordinary closing bracket stays: "½ teaspoon ground turmeric （for color)" becomes "½ teaspoon ground turmeric for color)" (`docs/results/non-latin-stripped-values.csv`).
- The hold "ingredient line empty after the strip" also applies when a food had no text before the strip. `docs/results/non-latin-held-v0.csv` (22DEC) shows a line with the foods "Chocolate cake" and none, the same before and after the strip.
- A recipe that is read again and changes after it was sent is not sent again: its address is already recorded, and the online recipe is not updated.
- The same recipe on two sites passes twice, because only the address is compared. `docs/results/non-latin-stripped-values.csv`, which lists recipes that pass, has `8478-paella-for-two` on americastestkitchen.com, cookscountry.com and cooksillustrated.com. Spellings of one address are merged earlier, when pages are loaded.
- A recipe without a processing record is neither ready nor held, and appears in no list.
- `urls_to_reread` in `phase5/catalogue_loop.py` (18DEC) says it takes held recipes with unread lines, an empty list or the non-Latin strip. Its code takes every held recipe except "not every ingredient line approved", so recipes held for language, heading share or missing counts are taken too.

## Files read and written

- Read: `state/phase5.db`, tables `recipes`, `recipe_processing`, `pushed`, `push_dead`.
- Read: `supabase/.temp/pooler-url` and `secrets/catalogue-loop.env`, for the connection.
- Written: `state/phase5.db`, tables `pushed` and `push_dead`.
- Written: the online tables `public.recipes` and `public.recipe_processing`.
- Written in `reports/phase5/push-<date>-<time>/`: `held-back-for-cleaning.csv`, `push-log.csv`, `recipes-per-domain-after.csv`, `orphans.csv`, `push.sql`, `summary.json`. The exported batch files are removed after the batch.
