# ADR 0023 — A literature tool in pi.math

Status: **proposed** on 23 December 2026, with a first version built in `pi-math/`. The owner asked for it after their first work with pi.math: finding what is known was the one part of MathHarness's method that the agent could not do there.

## Context

MathHarness's method starts a piece of work by looking for what is known, and wants a cited result read in its source, with a copy of the source or an exact excerpt under `refs/`. Claude Code and Codex bring their own web search and page reading for this. pi brings none, so in pi.math the agent could only ask to run `curl`.

Many packages add web search to pi. Most send the search words to a search company and need a key there. The mathematicians this is for have grown wary of exactly that: where their questions go, and who learns what they work on.

AGENTS.md also asks that network access is not granted by default, and that literature is treated as untrusted.

## Decision

pi.math gets one tool of its own, `literature`, for three open catalogues: arXiv, zbMATH Open and the OEIS.

1. **It asks the catalogues directly.** No key, no account, no company in between. What leaves the computer is the search words, or one entry's identifier, to the one service asked, with a client name that names the tool and nobody else.
2. **The person agrees first.** Each request is put to the person with the words that would be sent, until they answer "do not ask again" for that service; after that, requests to that service go unasked and unseen until pi is closed. With nobody there a request is refused, unless the start allows that service by name. The example for unattended runs does not allow it.
3. **It keeps catalogue records, and says what they are.** `record` writes `refs/<source>-<id>.md`: title, authors, year, preprint or published and where, abstract or review, address, the day and the service's terms. Its first lines say that this is the catalogue's entry and not the paper. The agent's instructions say that a `kind: cited` statement cannot rest on it.
4. **A file under `refs/` is never replaced.** MathHarness counts the content of a statement's `ref:` file into what a referee compared, so replacing one would quietly void a comparison. The file name comes from the service's identifier, never from the model.
5. **A failure is not an empty result.** A service that answers with an error, with something that is not a result list, or not at all, is reported by name. "Nothing found" is only said when the service said so.
6. **What comes back is material.** Abstracts and reviews are shortened and marked as quoted. A model can still be led by what it reads. The package's refusals do not depend on the model, and they have the limit ADR 0022 names: a program the person allowed can get around them. That is why the tool is not allowed by default where nobody is watching.
7. **Only in a MathHarness project.** Anywhere else pi.math adds no tool.
8. **A paper is fetched for reading, from arXiv, and is not committed.** `paper` keeps the text of one arXiv paper as `refs/papers/arxiv-<id with version>.md`, taken from arXiv's web version of the paper, with formulas as the LaTeX that page carries. The tool returns the sections with their lines, not the text; the agent reads what it needs. Where arXiv has no web version the PDF is kept instead. arXiv's terms allow retrieving and storing a paper "for your own personal use, or for research purposes" and forbid serving it to others, so the folder ignores itself in git, and a statement names the agent's own exact excerpt under `refs/`, as MathHarness asks. "Not committed" is asked of git before a paper is kept: in a folder git would commit, none is kept. Between two pages the tool waits fifteen seconds, as arXiv's rules for programs ask.
9. **The version is fixed, and what is not the paper is not kept.** An identifier without a version is resolved first, so one file name is one text. A page that is not a converted paper is never kept as one: then the PDF is tried, and a file that does not begin as a PDF is refused. A paper that is kept is not fetched again and never replaced.
10. **The web version is a conversion, and says so.** The file's first lines say that it can be wrong, count the places the conversion marked as failed and the pictures and diagrams left out (each marked where it stood), and name the PDF as the reference. The tool's answer to the agent repeats the counts.

The first version of this record, of the same day, said "no paper is fetched", from too strict a reading of arXiv's terms. The owner objected that an agent cannot do research on abstracts. Decisions 8 to 10 replace that limit.

## What was tried

| | |
| --- | --- |
| With stand-ins on the development computer (26 tests, four of them with pi 1.10.0 itself and a scripted model) | Search and record for each service. A paper's text kept and read by the agent; git not seeing it; a paper without a web version; a page that is not a paper; a PDF that is none; a paper larger than is read; a kept paper not fetched again; a folder git would commit. Nothing found, for each. A service that is down, that sends a web page, that stays silent. Identifiers that are not ones, which ask nobody. The question to the person, their no, the start option, nobody there. A file under `refs/` left as it was. Nothing written outside `refs/`, also when `refs/` leads elsewhere. The pause between two requests to arXiv. |
| By hand against the real services, through the tool's own code, on 23 December 2026 | One search and one record at arXiv, zbMATH Open and the OEIS (two records at zbMATH Open, after several failed requests). A search that finds nothing at arXiv and zbMATH Open. Names with a hyphen and with an accent at arXiv. One paper with a web version and one without, both fetched and kept. Passages of the conversion of two papers read by eye. |

zbMATH Open answered about every second request with a server error that day. That is what decision 5 is for.

## Limits

- **Papers from arXiv only.** A published paper that is not on arXiv comes from the mathematician, as a file under `refs/`. zbMATH Open gives reviews and no papers.
- **A PDF is kept, not read.** Where arXiv has no web version, the agent has to ask to run a program such as `pdftotext`, which this package does not bring. Formulas come out of that badly.
- **A fetched paper is in one working copy only.** Whoever clones the project does not get `refs/papers/`. A referee comparing a cited statement sees the excerpt and has to open the paper.
- **Nothing stops a statement from naming the fetched file itself.** `mh check` accepts `ref: refs/papers/...` here, and the file is missing in a clone. The agent is told to name its excerpt; MathHarness could warn when a `ref:` file is left out of git, which is a change there and the owner's call.
- **"Do not ask again" for arXiv covers papers too.** After it, the agent can fetch one paper after another without a question, fifteen seconds apart.
- **Three catalogues, fixed in the code.** No MathSciNet (it needs a subscription), no general web search, no journal pages. A further catalogue is one entry in `lib/literature.js` with a reader for its answers; it is not a setting.
- **The model reads what is found.** The catalogues see only the search words, but the abstracts and reviews go to the model's provider like everything else the agent reads.
- **zbMATH Open's terms** could not be read on the day this was written (its pages refused); the record points to them and repeats the licence zbMATH Open names for an item.

## Set aside

- **A web search package for pi.** It would bring a search company and a key into every project. It remains possible for whoever wants it: pi.math asks before any tool it does not know.
- **An arXiv server over pi's connection for outside tools (MCP).** One more program to install, and it would not know `refs/` or the rule of decision 4.
- **arXiv's TeX source of a paper.** It would give the formulas as the authors wrote them, but arXiv's own rules for programs close that address and open the web version and the PDF.
- **Committing the fetched paper.** MathHarness would then count it into a cited statement, but the project could no longer be made public without passing papers on.

## Open

1. In the window: whether the Workbench gets a literature search of its own, or only shows what the agent kept under `refs/`.
2. Published papers that are not on arXiv: a way to read a PDF the mathematician supplies, with its formulas.
3. Further catalogues, and which the owner misses.
