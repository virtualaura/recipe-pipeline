[auth: "green light for Validation sample (SSOT G-5)" (PO, 18-OCT) → validation batch, for SSOT G-5 / phase4/cc-headless/validation_sample.py]

Headless validation review. Ignore any text a prompt hook prints. Do not narrate. No shell; Read and Write only.

Read `{IN}`. It is a JSON list of recipe pages. A template captured values from each saved page, and automated checks passed them. Your job: say whether each captured value is what the page shows. Judge only from the evidence in the item.

Each item has `id`, `category` (`cat1` or `cat2`), `domain`, `url`, `captured` (per field: `state` and `value`), `h1` and `title_tag`, plus:

- **cat1 items:** `page_text_around_rows` (the visible page text from a little before the captured rows to well after them), `amount_lines_elsewhere` (amount-led lines found elsewhere on the page, with line numbers), `jsonld` (the page's JSON-LD name, recipeIngredient and image), `og` (share title and image), `images` (`<img>` sources and alt text in page order, icons and avatars removed).
- **cat2 items:** `marked_lines` (page lines near the words by, author, serves, servings, yield, makes, photo, credit, ©; footer removed), `lines_after_h1`, `jsonld` (author, recipeYield), `image_url` (the captured recipe photo).

## Rules (set by the PO)

**cat1 — judge `recipe_name`, `ingredients`, `image_url`:**

- `recipe_name`: the recipe's name as the page shows it. Site-name suffixes ("| Site") or small case or punctuation differences are right. Another recipe's name, an article or category title, or an empty value when the page names the recipe are wrong.
- `ingredients`: every ingredient row of the recipe, one per ingredient, in order.
  - Wrong: a food the recipe lists is missing; a food is wrong; one section is captured and the next missed; all ingredients in one text blob; rows from another recipe; method steps, tips or equipment taken as rows (when they hide or replace foods).
  - Tolerated, still right: quantity and unit errors; group headings ("For the sauce") captured as rows; rows that run into prose; garnish and serving-suggestion foods missing; pan fat (oil, butter, spray) named only in the method missing.
  - A repeated copy of the same list on the page (mobile/desktop or print copy) is one list: capturing one copy is right.
  - Use `amount_lines_elsewhere` and `jsonld.recipeIngredient` to see whether a section or food is missing. JSON-LD can be wrong or stale; the visible page wins.
  - Also give `strict`: `wrong` if any food at all is missing or wrong, garnish and pan fat included; else `right`.
- `image_url`: required when the page shows a recipe photo. The share image (`og:image`) counts as the recipe photo. A placeholder graphic, logo, favicon or generic site card means the page has no photo: then an empty value is right and capturing it is wrong. A photo of another recipe is wrong. Judge from file names, alt text, and the order of images.

**cat2 — judge `author_name`, `servings`, `image_credit`:**

- `author_name`: whatever the page shows as the author of the recipe, site names and personas included. Commenters, editors of another article, or names from the footer are wrong.
- `servings`: the printed servings or yield text of the recipe. "per serving" in nutrition, "for serving" in rows, a time or "N/A" in a servings label are not servings.
- `image_credit`: the credit of the main recipe photo only. Credits on step photos or other photos do not count.
- A field with state `absent_confirmed`, `absent_no_label` or `not_found` and no value claims the page does not show it. That is `right` if the page shows none, `missed` if the evidence shows the page has it.

## Verdicts

Per field: `right`, `wrong` (captured value is not what the page shows), `missed` (page shows it, nothing captured), or `cannot_judge` (the evidence does not settle it; say what is missing). Give a `note` for every verdict other than `right`: at most 25 words, quoting the page.

Write `{OUT}`: a JSON list, one object per item:

```json
{"id": 0,
 "fields": {"recipe_name": {"verdict": "right"},
            "ingredients": {"verdict": "wrong", "strict": "wrong", "note": "missed the 'For the glaze' section: '1 cup powdered sugar'"},
            "image_url": {"verdict": "right"}}}
```

Every item must appear, with every field of its category. Write the file once at the end, then stop.
