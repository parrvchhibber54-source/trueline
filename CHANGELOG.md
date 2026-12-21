# Changelog

Every number below was measured on the machine described in `docs/benchmarks.md` (1 vCPU,
Xeon 8375C, 2 GB RAM, Python 3.10), on a corpus the repository can rebuild: the demo corpora
from `demo/make_demo.py`, 4,000 and 50,000 documents from `tools/make_wide.py`, or the
fixtures. A figure whose corpus is not one of those does not belong here.

## Unreleased

### Unsupported file extensions

Ingestion now reports files it cannot read by extension and includes their total in the
`unsupported` entry of the skipped-file summary, rather than silently dropping them. #19.

### CI runs on Windows now, and the corpus digest no longer depends on the OS

The test matrix gains a `windows-latest` job on Python 3.11; acceptance stays on Ubuntu because it drives `make`. Making that job pass took four fixes that also matter outside CI. Tests and tools ran the extensionless `trueline` script directly, which Windows cannot execute, so they now run it through the interpreter. `git show` was handed a backslash path on Windows and found nothing, so the ref path is POSIX now. Ingest walked directories in filesystem order and wrote `documents.jsonl` with the OS line ending, and because the corpus digest is a hash of that file and the digest seeds question generation, the same corpus produced different questions on Windows; ingest now sorts the walk, normalizes line endings and paths, and writes LF on every OS. BM25 ordering and lexical sentence choice also round near-tied scores, so a different libm cannot flip a tie. No number in the README or the fixtures moved: the Ubuntu results are unchanged. #21.

## 0.4.2

### A verdict when nothing was scored
A corpus small enough to produce no scored questions used to print `recall@5 0.00 0/0 pass` and
then recommend a retriever, which is two contradictions in a row: nothing was scored, and the
advice was about the wrong thing. `init` and `run` now say there are no scored retrieval
questions and name what the corpus needs (a subject stated in one note and discussed in another),
which is the fix that actually applies.

### An accented word is folded before it is matched, and an old baseline needs a re-init
`bm25.tokenize` matched with `[a-z0-9][a-z0-9'+#._-]*`, which is ASCII only, so every letter with
a diacritic acted as a word separator: `Zürich` was indexed as `z` and `rich`, and a note saying
`café` could not be found by a question saying `cafe`. The text is now normalized with NFKD and
the combining marks are dropped before the same match runs, so `Zürich` contributes `zurich` and
nothing else, `café` and `cafe` meet each other, and `node.js`, `1.5` and `c++` are untouched
because they still go through the ASCII path. #23.

That changes what a stored baseline means. Tokenization is part of how a question is scored, so a
baseline recorded before this change ranks documents differently on the next `gate`, even though
the corpus did not move. Re-run `trueline init --force` deliberately, in a commit of its own, so
the new baseline is a decision someone made rather than a diff nobody read; the README's
re-baseline paragraph is the one to follow.

### Skipped folders
Ingestion reports skipped hidden and symlinked directories with relative paths. Known exclusions such as .git remain quiet.

### The bar is checked by a workflow now, not by a reply
`tools/pr_guard.py` runs on every pull request and posts one comment naming what
`CONTRIBUTING.md` still wants: a behaviour change with no test, a behaviour change with no
CHANGELOG line, a dependency added to the fast path, and a number in the README or the fixtures
changed without the command that printed it. It reads the changed file names, the description
and two copies of `pyproject.toml` through the API and compares them as text, so a pull request
from a fork is described without its code being run. When the list is empty, the comment is
taken back.

A first-time contributor gets one welcome comment pointing at `CONTRIBUTING.md`, and auto-merge
is switched on for every non-draft pull request, so a pull request that passes every required
check merges itself with a merge commit.

### Text encoding
Text extraction reports invalid UTF-8 as an encoding skip instead of indexing replacement characters.

## 0.4.1

### The registry marker this page claimed to carry
The 0.3.0 entry below says the page carries the `mcp-name` line the official MCP Registry
reads to prove ownership of a PyPI package. It did not: the line was never in this README, so
a publish to the registry would have failed validation on the package. It is there now, with
`server.json` beside it, and the version moves so the marker reaches PyPI inside a published
README rather than only in the repository.

### What this project rejects, and how a first patch gets in
`CONTRIBUTING.md` now says what gets closed and why, how to claim a good first issue, what a
review looks like and how long it takes, and what is expected of a model-assisted patch. Two
issue forms join the two that existed, one for a crash and one for a proposal, and the issue
chooser sends questions to Discussions and security reports to a private advisory.

No behaviour changed in this release.

## 0.4.0

### The version moves, because 0.3.0 named two different wheels
The PyPI upload of 0.3.0 was built from `2637897`, and the wheel attached to the `v1.1.0`
release under the same name was built from `8571656`. One number named two files, and nothing on
either page told a reader which one `pip install` would hand them. The release assets are gone,
the page's install instruction is the package name and nothing else, and the number moves so the
two cannot be confused again. The library code is the same as the 0.3.0 upload; what changed is
the version, the install line, and the checks that keep a second copy of the version from
creeping back.

The 0.4.0 files on PyPI and the 0.4.0 assets on the release come from one build of one commit,
so `trueline_gate-0.4.0-py3-none-any.whl` names one file wherever it is found.

### A question family that asks for a value, not for words
All six families asked for words a note shares with the question, so on a corpus where a subject
states one number and several notes discuss it without stating one, none of them asked the
question a person would ask: the lexical family could only produce a tie or a triviality.

`stated` is the seventh, and it asks for a value: "what is the retention in the note about jetty
hollow". It fires only where exactly one note states a number for one field and subject and at
least one other note mentions that subject, so the notes that discuss the subject without
stating a number are wrong rather than tied. It is generated last and given its own capacity
rather than a share taken from the other families, so a corpus where it finds nothing keeps
every question id, split and recall it had.

On the hard corpus it adds 29 questions. Scored questions go 65 -> 92, questions a ranking can
decide go 20 -> 34, and 29 of those pass: five decidable questions now fail, where before the
family there were none. On every other corpus in this repository it changes nothing at all:
demo 56 questions, quotes 21, quotes-imported 58, code 11, transcripts 9, pdf 7, team-notes 25,
wide 364, with the same ids, the same split digests and the same recall.

The hard corpus's fact sentence changed with it, to "the retention is 121 days for the pewter
gantry project" with one-word fields, because the label extractor names a field by the noun in
front of its number and "the retention window for X is 121" gives it "project". That moves the
ablation above: document 0.50 -> 0.60 and chunked 0.72 -> 0.93, so chunking is worth +0.33 and
the gap to chance is +0.57.

### The last word of every sentence was indexed with its full stop
`bm25.tokenize` kept a full stop as part of a token, because a dot belongs inside one for
`node.js` and `1.5`. It also ends every sentence, so a note that said "a childhood he was told
to forget." was indexed as `forget.`, and a question asking for `forget` could never match it.
8.3% of the tokens in the 61-note demo corpus ended in one. `tokenize` now strips sentence
punctuation from the end of a token and leaves `node.js`, `c++` and `1.5` alone.

Measured on the same corpora, before and after, with the full question set re-run each time:

| corpus | before | after |
|---|---|---|
| `demo/corpus-v1` recall@5 | 0.889 (24/27) | **0.926 (25/27)** |
| `demo/corpus-v2` (the bad import) | 0.704 (19/27) | 0.704 (19/27) |
| `fixtures/quotes` → `fixtures/quotes-imported` | 0.818, exit 1 | **1.000, exit 0** |
| `fixtures/quotes`, `fixtures/code`, `fixtures/transcripts`, `fixtures/pdf` | 1.00 | 1.00 |
| wide, 4,000 notes | 0.570 | 0.570 |
| wide, 10,000 notes | 0.248 | 0.248 |
| `trueline answers`, 40 dev questions | 19 answered, 14 cited (0.35), 15 verbatim (0.38) | **20 answered, 15 cited (0.38), 17 verbatim (0.42)** |

The one that matters is the quotes row. That corpus has been the repository's second
demonstrated regression, and both causes it named (a tag list outranking the gold note, and
one `unclear`) were this defect rather than the import: the gold note's answer word sat at the
end of a sentence and a tag note repeated the same word mid-list. The import adds 49 documents
of noise and regresses nothing, which is now the one measured precision case here:
`fixtures/expected.json` records exit 0, and the workflow and the acceptance suite assert it.
The demo's bad import still fails, now with six one-way flips rather than five (p=0.016).

### What a recall number can reach
`tools/ceiling.py` and `docs/ceiling.md` count the questions a corpus cannot answer by
ranking: a question whose content words appear in more than five notes is a tie, and no
retriever can decide it. On every corpus in this repository, every question a ranking can
decide already passes: 22 of 22 on the demo, 38 of 38 on the 4,000-note wide corpus, 1 of 1 on
the 10,000-note one. The headline recall of the large corpora is therefore a measurement of how
many ties their question sets contain, and the wide corpus's ties come from reusing 2-word
subject names above 576 subjects, which its own docstring says it must not do.

### A corpus where the answer is not a tie
Every corpus here is capped by its question set: on all of them, every question a ranking can
decide already passes, so the recall number cannot separate a good retriever from a bad one.
`tools/make_hard.py` builds the corpus that can. Forty projects, one long note per project
holding that project's answer among nine hundred words of project notes, and one to six short
notes per project that name the same project and field and state no value, so exactly one note
carries each answer. `python -m tools.chunk_ablation --folder /tmp/hard` measures three
retrievers on the same forty questions at k=5:

| retriever | recall@5 |
|---|---|
| five notes at random | 0.03 |
| BM25 over whole notes, the gate's arm C | 0.60 |
| BM25 over 100-word windows, mapped back to the note | 0.93 |

The corpus separates a retriever from chance by 0.57, and the second gap prices the "chunk long
notes before indexing" rule at +0.33. The only difference between those two rows is where the
windows are cut, which makes this the first ablation here that isolates length, so the rule's
basis in `trueline_gate/rules.py` moves from `hypothesis` to `measured`.

What it does not fix: the generator's own question set on the same corpus is 137 questions, 45 of
the 65 scored ones are ties, and the 20 a ranking can decide all pass. The lexical family asks
"what did I write about X and Y" with the rarest words of a sentence, and those give it only two
cases, unique to the note (trivial) or shared with other notes (a tie). Closing that needs a
family that asks for a value the note has to contain, which is a change to `qgen.py`.

## 0.3.0

### The `v1` tag now points at this release
`v1` is the moving major tag the Action is used through, and it was still on the 0.2.0 commit,
so `uses: phanindrasai27/trueline@v1` ran the generator that produced 25 demo questions where
the page said 56. It now points at `8571656`, the same commit as `v1.1.0`, so `@v1` and
`@v1.1.0` run the same code. The 0.2.0 release keeps its own tag, `v0.2.0`, with its wheel and
sdist attached; pin `@v1.1.0` if you want a fixed point.

### The README's numbers, re-measured against the code that ships
Every figure on the front page was re-run on this commit and the page now quotes what the
commands print. The released wheel was two commits behind `main`, so the demo a stranger
installed produced 25 questions where the README claimed 56, and the transcript headed "nothing
is edited for length" came from a build with 42 dev questions. Corrected here: the opening
percentage (4.0% to 2.0%, which is what `python -m tools.show_gap` prints), the `demo/corpus-v1`
recall row (1.00 to 0.89), the `fixtures/quotes` row (0.86 to 0.82), the 200-note question count
(95 to 148), the whole red-gate transcript, the `explain` id (`q-lexical-009` to `q-lexical-010`,
because the question ids moved when the set changed), and the answers block (12 dev questions to
the first 40). The coverage figures were right and now name their method: they are counted from
the `sources` in the question set `init` writes.

The README also carries the `mcp-name` line the official MCP Registry reads to prove ownership
of a PyPI package, so publishing does not need a second commit to the page.

### A note with no date no longer borrows the file's
Ingest fell back to the file's modification time when a note carried no date of its own, and
the recency family answered those notes' questions from it. That made the digest a fact about
the checkout: a fresh clone writes different mtimes, so identical content digested differently
on two machines, and a gate whose answer depends on when a file was checked out is worse than
a gate with fewer questions. Ingest now records `date: null` for a note with no date, and a
subject stated in such a note is left out of the recency family entirely, because the corpus
cannot establish which of its values is current. `gate` prints how many documents that affects.

Measured on `fixtures/code`, six source files that carry no date: on the shipped code the
same six files digested `c6a442043e27` in one checkout, `e41f72811795` in a second and
`e0628e8d163e` in a third, differing only in their mtimes; on this branch all three digest
`bdd78473cbff`. No question count in this repository moved: demo 51, team-notes 28,
quotes 25, code 11, transcripts 11, pdf 7. `tests/test_undated.py` fails against the old code
and passes against this one.

### The README carried two copies of ten sections
The previous change inserted a second copy of everything from "What it does not do" to the end
of "What a red gate looks like", so the page carried ten headings twice and the acceptance
suite ran seventeen of its commands twice. Both copies also kept figures from before the
question set changed: 25 demo questions where the tool prints 51, 17 questions on
`fixtures/quotes` where it prints 25, and a paired test on 205 dev questions where it runs on
375. The duplicate is deleted, every figure is one the tool prints, and `tests/test_readme.py`
fails if a section appears twice.

### What the gate can catch, at a given question count
New section, with both rows measured on corpora this repository rebuilds. On the 61-note demo
the lexical arm scores 21 dev questions, so one broken question is 4.8% and two fail the 5%
aggregate guard, while one flip is p=0.500 for the paired test. On 4,000 notes it scores 321,
so one question is 0.3% and the aggregate needs seventeen. The paired test needs five one-way
flips whatever the size of the set. Coverage decides what can be seen at all, 27 of 61 notes on
the demo and 400 of 4,000 on the wide corpus, and the protocol cause is the guard that does not
depend on either count.

The same stale figures in `docs/benchmarks.md` and `docs/positioning.md` are corrected: the wide
corpora yield 464 questions (375 dev, 89 sealed, split 79bc6b427171) at both 4,000 and 50,000
documents, and the benchmark's scoring rows are per query now, with the totals given as
arithmetic on that question count.

### A harder question family, and the measurement that says how hard
Word overlap answers most of what this tool asked. Measured with `python -m tools.question_margin`
before this change: on the 61-note demo the gold note was the top document by plain word overlap
for 28 of 28 scored questions, 17 of them by a margin of 0.2 or more; on `fixtures/quotes` 16 of
16, all wide. A question a bag of words already answers cannot tell a good retriever from a bad
one, so the set now carries a sixth family:

- **supersede** asks for the value the newest note contradicts, and names the newest value in the
  question: "What was the retry budget before we changed it to 250 ms?". Overlap points at the
  newest note; only the dates say which value came first. It is the recency family inverted.
- the lexical family gives up half its share to it (0.40 of the limit to 0.30, supersede takes
  0.20), and the default limit is now one and a half questions per document instead of one, so the
  share of notes a question covers does not fall: the demo still covers 29 of 61 notes, a
  200-note corpus 90 of 200.

Measured after, and the honest answer is that it moves one corpus and not the others: on the demo
the gold note is still the top overlap match for 32 of 32 scored questions (100%, unchanged), and
the trivial share falls only from 61% to 59% because the lexical family still fills most of the set.
`examples/team-notes` does move, 16 of 17 top (was 15 of 15) and trivial 71% (was 80%).
`fixtures/quotes` and `fixtures/code` are unchanged at 100%, because those notes carry no values
for supersede to work with.
The demo's known breakage is still caught: corpus-v2 gates exit 1, 2 of 46 dev questions regressed,
near-duplicate dilution, and deleting the note a question came from still exits 1 on `note removed`.

New question counts, measured: demo 55 (46 dev, 9 sealed), `examples/team-notes` 30 (26 dev),
`fixtures/quotes` 21 (17 dev), transcripts 13, code 11, pdf 7; the 4,000-document corpus 364
(291 dev, 73 sealed, split b4dc1b027c97), where `python -m tools.show_gap` still fails the paired
test at p=0.016 with the aggregate passing at 2.0%.

### A value belongs to its label, and a unit is not a subject
The supersede family joined every term in a sentence to every value in it, so `examples/team-notes`
produced "What was the budget before we changed it to 42?" with the answer 400, which is the
postmortem's number: the subject and the value sat in the same sentence but not the same clause. And
the subject filter let a unit through, which is where "What is the current second?" came from.

- a value is bound to the label in front of it inside its own clause: "the retry budget is 400
  rupees and the queue depth is 20" is two clauses, not four subjects
- unit words are rejected as subjects in both families (ms, seconds, minutes, gb, records, items...)
- `_nounish` accepts the copula, so "the budget is 42" makes budget a subject, which it did not before
- the noun check runs against the document, not the whole corpus: the corpus-wide regex was
  quadratic and took a 4,000-note init from 1.5 s to over a minute

Measured after: the demo's four hard questions are correct now, "What is the current timeout?" 60
seconds and "What was the timeout before we changed it to 60 seconds?" 45 seconds, and
"current second" is gone. The demo's trivial share (top by word overlap, margin >= 0.2) falls from
59% to 55%. `examples/team-notes` produces no hard question at all now, because its one subject did
not survive the clause binding, so its margin numbers are back to 100%: precision cost that corpus
its answers.

The ceiling is the corpus, not the generator. Counted on the shipped corpora, the number of
subjects that carry two dated values with a rare label is 2 in the 61-note demo, 1 in
`examples/team-notes`, and 0 in `fixtures/quotes`, `fixtures/code` and `fixtures/transcripts`; on
the 4,000-note wide corpus it is 0 as well, because its labels repeat too often to be rare. The
lexical family fills the rest because on those corpora nothing else can, so question difficulty is
limited by how much a corpus restates a subject over time. The demo's moved corpus is caught more
sharply for it: 5 of 46 dev questions regressed, p=0.031, so the paired test fires rather than only
the aggregate.

New counts, measured: demo 56 (46 dev, 10 sealed), team-notes 25 (21 dev, 4 sealed), transcripts 9
(9 dev, 0 sealed); quotes 21, code 11, pdf 7 and the wide corpus 364 (291 dev, 73 sealed, split
b4dc1b027c97) unchanged.

0.3.0 was the first version published to PyPI, on 2026-12-21, from `2637897`. The publish job
stays behind `publish: true`, so a tag on its own is a version marker and publishing is a
dispatch.

## 0.2.0

### The gate decides on a paired test, not only a threshold
`gate` runs McNemar's exact test on the questions that changed state (`--alpha`, default
0.05) and keeps the 5% aggregate drop as a second guard. Measured on the wide synthetic
corpus (`python -m tools.show_gap`): six of 205 dev questions break, recall falls 4.0%,
inside the tolerance, so the old percentage-only guard passed it; the paired test fails it
at p=0.016. On the demo and fixture corpora the aggregate is the guard that fires: one flip out of twenty is p=0.500, which the paired test cannot distinguish from noise, so the run fails on the tolerance and passes with a warning when the tolerance is loose enough.

### Question sets scale with the corpus
The families were capped at 8, 8, 6, 8, so no corpus produced more than about 28
questions. The per-family caps are no longer a hard ceiling of 30: they scale with the document
count, up to 1,000 questions. The demo corpus now yields 25 questions rather than 28, because the recency family stopped asking about words the corpus does not use as nouns; the fixture corpus is unchanged at 17
included; the 4,000-document corpus built by `tools.make_wide` yields 264 questions (205 dev, 59 sealed).

### Dense arms are the default when the machine can run them
`gate` gates every arm the machine can run (lexical, dense, hybrid with fastembed
installed) and prints which it chose. `--fast` forces lexical, `--full` forces dense.
Embeddings are cached by content hash in `.trueline/embeddings.json`, so a gate that
re-runs on an unchanged corpus embeds nothing.

### Scale: three fixes, in the order they mattered
- A quadratic set rebuild in `gate` (the set of current document ids was rebuilt inside a
  comprehension over every document) made a 50,000 document gate take minutes. Fixed:
  50,000 documents went from over 100s to 9.4s cold and 5.4s warm; 4,000 from 1.63s to
  1.21s cold and 0.84s warm.
- BM25 scoring was a pure-Python loop over every document for every query term. It now
  uses an inverted index and a numpy accumulation, with the pure path kept for the
  zero-dependency promise and a test that the two agree exactly: 4,000 documents
  5.71 ms/query to 0.14 ms/query (41x), 50,000 documents 103.3 ms/query to 1.70 ms/query
  (61x).
- An incremental manifest of path, size and mtime, so a gate on an unchanged folder reuses
  the last parse instead of re-reading every file.

An IVF approximate index for the dense arms was built, measured and not shipped. The exact
scan is not where the time goes: parsing and the cold embedding pass dominate a warm dense
gate by a wide margin, so the index would have bought a fraction of the total and added
recall risk to the number the tool exists to measure. No figure is quoted, because the
measurement was taken on a corpus that is not in this repository.

### An MCP server, so an agent can gate its own change
Four of the five verbs are MCP tools over stdio (`pip install '.[mcp]'` from a clone, then `trueline-mcp`),
each running the CLI as a subprocess so there is one code path and the MCP answer is the CLI
answer. A test asserts that equality. The worked run in `docs/mcp.md` is
`python -m tools.mcp_demo`: gate fails on the moved corpus, explain names the mechanism and
the fix.

### The verdict as a file
`gate --report` writes the same run as a dark HTML page (one file, no scripts, no external
assets) or a Markdown pull request comment, chosen by extension. The action takes the same
path through a `report:` input, and `docs/ci-report.md` has the workflow that posts the
comment and keeps the page as an artifact.

### Gate your own retriever
`--retriever module:factory` gates any object with `search(query, k)`, with adapters for
LangChain and LlamaIndex that import neither. Swapping the retriever is reported as a change
of instrument and fails, because a drop against a different retriever is not a regression.

### Answer quality, opt-in and separate
`trueline answers` reports, with no model, how many questions were answered rather than
refused, how many cited the note the answer came from, and how many contained the expected
answer verbatim. `--judge` adds a model and refuses to run without `TRUELINE_LLM_URL`. The
gate never calls it.

### The old harness is gone
The tree carried two projects: this four-verb gate and an older multi-arm eval harness.
The harness is removed (fourteen modules, eight tools, two scripts that called a `src`
package that never existed, `requirements.txt` and the devcontainer that pulled torch,
`configs/models.yaml`, the hand-written question set in `evals/`, a write-up describing arms that
no longer exist, and a stale `results/report.html`), and `docs/decisions.md` and `docs/novelty-audit.md` left
before anything else because they measured a private vault and read as notes to self.
What survives is what the gate depends on: the four arms (BM25, dense, hybrid, rerank), the
nine mechanisms in `rules.py`, and the counting-drift rule.

### Corpus and packaging
`tools/make_wide.py` builds a large, easy, synthetic corpus from a stated model with a
fixed seed, and `tools/show_gap.py` reproduces the paired-test measurement on it.
`docs/benchmarks.md` records the machine, the generator command and the per-stage profile.
Version metadata, classifiers, optional extras and project URLs are ready for PyPI.

## 0.1.0

First cut: four verbs (`init`, `run`, `gate`, `explain`; `answers` came later), questions generated by rule with
a sealed split, mechanism diagnosis with a fix per mechanism, a composite action, and two
workflows. The demo corpus and the second corpus shape both gate as documented, and the
pull-request baseline bug is fixed with a test that builds a real repository to prove it.
