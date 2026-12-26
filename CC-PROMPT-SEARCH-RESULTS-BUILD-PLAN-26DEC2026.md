# Claude Code prompt: write the search-results build plan

Written 26 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This prompt is the instruction for writing that plan. The side feature is not built in this chat.

The file CC writes is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`.

Kind of work: plan writing only. No tool code, no CSV write, no thumbnail extract, no deletion, no network fetch, no pipeline command, no corpus run.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`.
2. CC records the start state with `git status -sb` and `git log --oneline -5`. CC writes only what those commands show.
3. CC lists `/Users/laura/GitHub-mini2025/recipe-pipeline/search-results/` and reads every `.webarchive` there with Python `plistlib`. A sentence from this prompt about those files is not evidence. CC re-runs the read and writes only what that read shows.
4. CC writes the build plan. CC does not write the extractor. CC does not invent a PO acceptance.
5. This chat does not start the build.

## 1. Roles

- **CC** writes the build plan. CC does not start the build. CC does not treat a recommendation as a PO answer.
- **The PO** answers any remaining open decision the plan lists. Until those answers exist as PO text, the plan leaves the point open.
- A later chat builds from the accepted plan. That chat is not this chat.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Each needs its own PO go. Reading the saved Web Archives needs no go. A network fetch is not part of this feature.
- `recipe-global-database` is frozen. It is read. No code is changed there. Backlog writes still run from that repository: `python3 -I tools/backlog_sync.py`, guide `backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md`.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it. The test is run before reporting, where it can be.
- Every count quoted to the PO comes from a saved script that writes a CSV the PO can open. The plan-writing chat may run a read-only inspect of the Web Archives. If it quotes a count, it saves that inspect as a script named in the plan, and the script writes a CSV under `/Users/laura/GitHub-mini2025/recipe-pipeline/search-results/` or under `work/`. Result files over 1 MB stay out of git.
- After writing the build plan: `venv/bin/python tools/date_stamp_doc.py CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`. Then remove any date that landed on a function name.
- Commit only when the PO asks. This prompt does not ask for a commit.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done.
- Chat: 150 words by default, 300 at most. No tables. One plain line before each tool call.
- The v0.1 pipeline build is separate work. This plan does not change pipeline steps, `state/`, `input/masters/`, or corpus commands.

## 3. Settled PO decisions, 26 December 2026

These points are decided. The plan writes them as rules. A decided point is not asked again.

- The work is a side tool. It stays outside the pipeline steps for now.
- Input is a Google search listing page saved from Safari as a Web Archive (`.webarchive`). Safari may show only the search terms in the address bar. The Web Archive keeps the real `https://www.google.com/search?...` address. The query is read from that address.
- Best practice for the save, given no fetch: Web Archive, after the results and thumbnails have loaded. HTML-only save is out of scope.
- One saved page is one Google results page. The PO may scroll before saving, so one file can hold more links than the first screen.
- Keep every non-Google URL on the saved page, including recipe sites, social, and video.
- Drop Google’s own links, including `google.` hosts, `gstatic.com`, `googleusercontent`, and `about.google`.
- Thumbnails are Google’s result pictures already stored in the Web Archive. A picture that is not in the save stays missing. No download from the web.
- Research stats are out of scope.
- Output folder: `/Users/laura/GitHub-mini2025/recipe-pipeline/search-results/`.
- One CSV for the whole folder, not one CSV per page.
- CSV columns: query, source file, URL, title, thumbnail file. Rank is not a column. The PO dropped rank on 26 December.
- KISS. No extra recipe-looking filter.

## 4. What the first reads showed, to be re-checked

These notes are from a Python `plistlib` read on 26 December in the scoping chat. CC re-reads the folder. If the folder or the markup differs, the plan writes the new reading.

- The Web Archive is a binary plist with `WebMainResource` (HTML) and `WebSubresources` (scripts, CSS, images).
- On the first lentil save, the main resource URL was `https://www.google.com/search?q=lentil+prosciutto+sweet+potato+stew&client=safari&...`.
- Classic result headings (`h3`) stayed around 9 to 11 per page. Unique non-Google links after scroll were higher: lentil 22 recipe-site links and 0 social; curry tofu first save fewer than the second save of the same query; chicken and broccoli each held dozens of recipe-site links plus YouTube, Facebook, Instagram, Reddit, or Quora.
- Two files can be the same query: `curry tofu` and `curry tofu` with a `Search2` suffix. File names can hold a no-break space, a combining accent, or a spelling error from the search.
- Thumbnails in the saves include `data:image` payloads in the HTML, image subresources, and some `encrypted-tbn0.gstatic.com` addresses. Matching a picture to a result URL is not yet a settled method. The plan must name the method from a re-read of the markup, or leave the unmatched case as an open point.
- A result can have a URL and no title, or a title and no thumbnail. The plan names what the CSV writes in those cells.

On 26 December, `ls` of `search-results/` showed 11 `.webarchive` files and no extractor, no CSV, and no thumbnail folder. CC lists the folder again.

## 5. What "comprehensive build plan" means

The build plan is the file a later build chat can carry out without inventing a command, a path, a go, or a check.

It is comprehensive when all of the following hold.

- Every settled decision in this prompt is written as a rule.
- Every remaining open decision is listed as open, with what it decides and what the action does.
- The extractor path, arguments, interpreter, reads, writes, and how to run it are named. The plan does not claim the tool exists.
- Fixture tests are named. Tests use a small throwaway Web Archive or HTML fixture, not a live Google fetch.
- The run on the PO’s saved pages is a write to `search-results/`. The plan says whether that run needs a PO go. It is not a corpus pipeline run. It is not a network fetch.
- `.webarchive` files in `search-results/` are tens of megabytes. The plan says which outputs stay out of git, and proposes `.gitignore` lines. It does not treat a proposed ignore line as already accepted if the PO has not said so. Files over 1 MB stay out of git.
- Acceptance is a command: the CSV exists, each kept URL is a non-Google `http` or `https` link from a named source file, thumbnail files named in the CSV exist on disk when the save held the picture, and a second run on the same folder does not duplicate rows unless the plan names a rebuild rule.
- Duplicate URLs, two saves of one query, YouTube links that differ only by a time stamp, and Google redirect wrappers are each given a rule from the markup, or left open with the check that showed them.
- A later build chat can start from the paste text in the build plan.

## 6. What the build plan must contain

CC writes these parts, in this order. Each part is paragraphs with sub-points.

1. **Start.** How a later build chat starts. The files it reads. The start-state commands. That the build waits for the PO go to write the tool.
2. **Rules.** Side tool. No pipeline change. No network. Evidence. One current file for the extractor, without a version in its name. Scripts saved and named in the plan, with how to run them.
3. **Goal and acceptance.** The CSV and thumbnail files. The command that measures each acceptance line.
4. **Open decisions and goes.** Any point this prompt did not settle. The go to write outputs into `search-results/`.
5. **What is there today.** Folder list, file sizes, query from each Web Archive URL, counts of kept URLs, from checks CC runs in this chat.
6. **Extract method.** How the query, URL, title, and thumbnail are read from the Web Archive. What is dropped. How a thumbnail already in the save is written to disk. How a missing thumbnail is recorded.
7. **Files and commands.** Extractor path. CSV path. Thumbnail folder path. Fixture tests. `.gitignore` proposal.
8. **Build steps.** Ordered work for the later build chat. After the tool exists: run on the saved pages, CSV the PO can open, counts from that CSV.
9. **PO validation.** The CSV and a sample of thumbnail files. English recipe URLs in any file shown to the PO.
10. **Paste text** for the later build chat.

## 7. What this chat reports

Chat names the plan path, the checks run, any open PO question, and the next go. 150 words by default, 300 at most.
