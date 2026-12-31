# Development

[Overview](../../README.md) · [Contributing](../../CONTRIBUTING.md) · [Changelog](../../CHANGELOG.md)

For people who change Math Factory. How to use it is in the [user pages](../guide/README.md).

| Page | Use it to |
| --- | --- |
| [Setup](setup.md) | Run Math Factory from a checkout, the checks and the full test suite |
| [The window](window.md) | Run, test and package the Electron shell |
| [pi.math](../../pi-math/README.md) | The package for the pi agent: what it does, how to try it in a terminal, its tests |
| [Website and pictures](website.md) | Build the website from the user pages, take the screenshots again |
| [Make a release](release.md) | Set a version, tag it, read the draft CI builds, rebuild the same bytes |
| [Run modes and storage](operations.md) | Every command, where Math Factory keeps its data, and the checks to run |
| [Security](security.md) | What is trusted and what is not, what a review found and fixed, which risks are accepted |

The rules are in the [engineering contract](../../AGENTS.md), the decisions in the [ADRs](../adr/README.md). What changed, release by release: the [changelog](../../CHANGELOG.md). Commands at a glance: [run modes and storage](operations.md).

## Tried with

CI and the pinned examples use MathHarness 1.0.0a3 at a fixed commit. Users get the newest release. The full suite also passed with 1.0.0a4 on 20 December 2026. Try a new MathHarness release before telling users to install it: set `MF_MH` to its `mh` and run the full suite.

## Adding or changing a user page

A page in `docs/guide/` is read by somebody who has only the installed program. So it names no launcher, milestone or decision record, links only to its neighbours or the web, and says only what a person can do with a release. `tests/test_docs.py` checks the first two. Its place in the order is its place in [the list](../guide/README.md); the website uses the same list.
