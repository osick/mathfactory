# Reviews, publications and co-authors

[All pages](README.md) · Before: [Settings and Help](settings.md) · Next: [Install: details](install-details.md)

Statements, proofs, signatures and machine checks are in the project's Git repository, and your co-authors get them from there like any other file. Math Factory adds what happens outside: a review you received from a person, a publication, a journal's decision. These are files in the project too, in `.mathfactory/records/`, so co-authors see them after a merge.

Because anyone could write such a file, a record counts only when its author has signed the commit that adds it.

## Record a review, a publication or a journal decision

In a project opened with `mathfactory open`, the Workbench has the forms:

| Stage | Button | You say |
| --- | --- | --- |
| Reviews | **Record a review** | whether the reviewer found it correct, raised a problem or found it wrong; what was reviewed; where the report is; whether the reviewer is independent |
| Publication | **Record a publication** | what was made public, and its link: arXiv, a public repository, a web page |
| Publication | **Record a journal decision** | the journal and the version; submitted, accepted or declined; where the decision can be checked |

1. **Continue** shows the record in words, and the exact file behind a closed line.
2. **Write the record** writes that one file and nothing else.
3. The page then shows the commands that make it count. Run them in your own terminal. In a project that has no list of signers yet, they also create it with your key. If the list is there and your Git signs every commit with your listed key, **Commit…** in [History](files-and-history.md#commit) does the same.

Until you commit it signed, the record is listed under **Not counting yet**. **Make it count** on it shows the commands again. A file you have not committed you can still delete.

- **A record is never changed.** **Update this record** writes a newer one that replaces it, for example when a submission is accepted. The same form withdraws it.
- **Name a reviewer only with their consent**, under **More**. Without it, leave the name out. A record holds no e-mail address, and no report text.
- **What finishes a stage:** for Reviews, an independent review of the goal that found it correct. For Publication, any way of making the goal public, or its acceptance by a journal. A refusal is listed and says nothing about the mathematics. A review that found it wrong sends you back to Results.

## Set up signing once

A record counts only if the commit that added it is signed with your SSH key and the key is listed in the project. Git signs with SSH keys since version 2.34.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/mathfactory          # or use a key you have
git config --global gpg.format ssh
git config --global user.signingkey ~/.ssh/mathfactory.pub
git config --global commit.gpgsign true              # sign every commit
```

## List the co-authors

One person, usually whoever started the project, creates `.mathfactory/allowed_signers` with one line per co-author: a handle, then the public key.

```
someone ssh-ed25519 AAAAC3NzaC1lZDI1NTE1AAAAI...
colleague ssh-ed25519 AAAAC3NzaC1lZDI1NTE1AAAAI...
```

- **The handle** is the name a record gives as its author (`by`). Use a GitHub login or a similar handle, never a private e-mail address: the file is committed and everyone with the repository can read it.
- **The first commit** of this file is trusted as it is. Commit it signed.
- **Each later change** must be signed by someone listed in the version before it. Otherwise no record in the project counts, and the Graph says why.

## Merge without losing signatures

A squash merge or a rebase on GitHub or GitLab replaces your commit with a new one, and its signature with it. A record that arrives that way is shown as unsigned. Merge pull requests that carry records with a merge commit, or fast-forward.

## What the Graph shows

- **A record that counts** makes that kind of evidence established. A review does so only if it says that the reviewer was independent; otherwise it is partial. The Graph names the person who signed.
- **A record that does not count** stays visible on a link marked "unsigned · does not count". This covers records that are uncommitted, unsigned, signed by an unlisted key, or signed by someone other than the person it names.
- **A stale record** is about a statement that changed, or that changed something it uses. A changed proof leaves it current, as in MathHarness.
- **A record about a statement that no longer exists** is shown as orphaned.
- **A record withdrawn or corrected** by its own author is shown as superseded.
- **A file that is not a valid record** is listed under Errors.

Do not add `.mathfactory/` to `.gitignore`.
