CodeMirror 6 (MIT, see LICENSE) as one script, codemirror.min.js, exposing the
global CM. It shows source and changes in the Files area (ADR 0018), read-only;
the same component becomes the editor if one is built later.

CodeMirror publishes ES modules only, so this file is built, not copied:
vendor/codemirror/ holds the exact package versions (package.json and
package-lock.json), the list of what is taken (entry.js) and the command.

  cd vendor/codemirror && npm ci && npm run build

The build is reproducible: it gives the same bytes, whose SHA-256 is checked
in tests/test_scripts.py. Versions:

  @codemirror/state 6.7.6, view 6.44.3, language 6.13.1, commands 6.11.2,
  search 6.7.3, merge 6.13.0, lang-markdown 6.5.3, lang-python 6.2.1,
  lang-json 6.0.2, legacy-modes 6.5.5, @lezer/highlight 1.2.5;
  built with esbuild 0.28.2.

All 22 bundled packages are MIT licensed; their licences are in LICENSE.
Loaded locally, no network access.
