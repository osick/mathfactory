# CodeMirror bundle

Builds `src/mathfactory/static/codemirror/codemirror.min.js`: CodeMirror 6 as one script for the page (the global `CM`). It is used by the Files area ([ADR 0018](../../docs/adr/0018-files-area.md)).

```bash
npm ci          # the exact versions of package-lock.json
npm run build   # writes the bundle; the same input gives the same bytes
```

`entry.js` lists what the page takes. After a change here, update the SHA-256 in `tests/test_scripts.py`, the versions in `static/codemirror/README.txt`, and the licences in `static/codemirror/LICENSE` (one section per bundled package).

`node_modules/` is not committed.
