# Website and pictures

[Development](README.md) · [User pages](../guide/README.md)

**The website is not online.** Putting it online is a maintainer's step. CI builds it and keeps it as an artifact to look at, nothing more.

The workflow *Website* (`.github/workflows/site.yml`) puts it online with GitHub Pages. It is started by hand only, and each of its jobs does nothing while the repository is private: a site is public on the web whatever its repository is. On 26 December 2026 it had not run yet. Before its first run, GitHub Pages is set to *GitHub Actions* as its source in the repository's settings.

## Build it

```bash
node tools/site.js            # writes dist/site/
python3 -m http.server -d dist/site 8080 --bind 127.0.0.1
```

There is no second copy of the text: the start page is `docs/site/index.html`, every other page is made from `docs/guide/`, in the order of its [list](../guide/README.md). The generator is one script without dependencies; it uses the Markdown library the program already ships. The site loads nothing from other servers, sets no cookie and needs no script. The build stops on a link that leads nowhere.

## Take the pictures again

```bash
MF_MH=$(which mh) MF_ERDOS=/path/to/mathharness/examples/erdos-straus \
  python tools/pictures.py
```

This starts Math Factory with the public example and the small project of [Your first project](../guide/first-project.md), in an empty home folder, and writes `docs/guide/images/`. It shows no private link, no real person's project and no folder of this computer. Look at each picture before you commit it. Do this after every change that can be seen in them.

`--tour film.webm` records the short film of the start page instead. Make it smaller before you keep it:

```bash
ffmpeg -i film.webm -c:v libvpx-vp9 -crf 40 -b:v 0 -an docs/site/tour.webm
```

**The picture of the Partner** comes from the browser test (`MF_PICTURES`), with a scripted model; the page says so.

## Before it goes online

- The address of the public repository is written in `docs/guide/` (install, privacy, troubleshooting), `docs/site/index.html`, `README.md`, `.github/ISSUE_TEMPLATE/`, and in Help (`src/mathfactory/static/settings.js`). If the public repository gets another name, change it there.
- `SECURITY.md` and `CODE_OF_CONDUCT.md` send people to "Report a vulnerability". That button exists only after a maintainer switches on *Private vulnerability reporting* in the repository's settings.
- The pages tell people to download from the release page: there must be a published release.
- A deployment job for GitHub Pages is not written.
