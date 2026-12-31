# Stand-in answers

These files follow the answers arXiv, zbMATH Open and the OEIS gave on 23 December 2026. The content is made up:
no title, author, abstract or review here is a real one. The tests serve them from this computer; no service is
asked.

One part is not copied from a recorded answer: the published item of zbMATH Open. Its service failed while the
raw answer was to be recorded, so the item follows what the tool showed for two real records that day (the
identifier, the kind of document, the review, the DOI), and its `database` value is assumed.

`arxiv-paper.html` follows arXiv's web version of a paper (a page made from TeX by LaTeXML), cut down to the
parts the tool reads, with a few traps: text around the paper, a formula without LaTeX, a failed macro.

`openmath-models.json` is different: it is the example list of models in Open Math OS's public guide for pi
(`https://os.openmathmodel.org/v1/doc/pi`), copied as it stood on 23 December 2026. It is the guide's example, not
an answer recorded with a key. The platform's own answer to `GET /v1/models` was compared on the same day: the same
ten entries, wrapped as `{ "object": "list", "data": [...], "first_id", "last_id", "has_more" }`. `platform.js` wraps
them the same way.
