# Your first project

[All pages](README.md) · Before: [Install](install.md) · Next: [The Workbench](first-steps.md)

Two short walks. The first looks at a finished example. The second takes a small question of your own from the problem to a signed proof, in about fifteen minutes. You need the program, in its window or in a browser; no Lean and no account.

## Look at an example

MathHarness comes with a real project: the Erdős–Straus conjecture, that 4/n is a sum of three unit fractions for every n ≥ 2. It is open. The project holds what was proved on the way, partly in Lean.

Copy it to a folder of its own and give that folder a first commit:

```bash
git clone https://github.com/osick/mathharness
mkdir -p ~/math
cp -r mathharness/examples/erdos-straus ~/math/
cd ~/math/erdos-straus
git init && git add -A && git commit -m "Start"
mathfactory open
```

(`mathfactory open --browser` if you have no window.)

The project opens in the **Workbench**.

![The Workbench with the Erdős–Straus example: seven stages, from Problem to Publication, and below them the results with one statement in detail](images/workbench.png)

Try this:

1. Click **Results**. On the left are the statements, those still open first. Click one: its text, how far it got, and what it rests on.
2. Click **Certificates**: the statements that a Lean proof checked.
3. On a statement, choose **Show in Graph**: where it stands between what it uses and the goal.
4. Choose **History** in the menu: how the project got there.

## Start your own

We prove that the sum of the first *n* odd numbers is *n*². The mathematics is easy, so that you can watch the steps.

### 1. Make the project

Choose **Projects** in the menu and press **New project…**. Fill in:

- **Title:** *Sums of odd numbers*. The folder's name follows from it.
- **In:** where the folder goes, such as `~/math`. The window has a button to choose it.
- **The question:** *What is $1 + 3 + 5 + \dots + (2n-1)$ for a positive integer $n$?*
- **What would count as an answer:** *A closed formula in $n$ with a proof for every $n$.*

![The form for a new project: title, folder, place, the question and what would count as an answer](images/new-project.png)

If Git does not know you yet, the form also asks for a name and an address. Every commit carries them, and everyone who gets the project can read them.

Press **Continue**. Math Factory shows what will happen and the exact command, `mh init`. Nothing has run yet. Press **Make the project**. The project has its first commit, *Start*, and opens in the Workbench.

### 2. Accept the problem

Your question is in `PROBLEM.md`. You can still change it there, in your editor; in the window, **Open in editor** opens it. Press **↻** at the bottom of the menu to read the project again.

When it says what you mean, press **Accept the problem**, then **Continue**: again the exact command first, `mh problem accept`. Press **Run**. The stage is done, and from now on a change to the question needs a reason.

Every action works this way: you see it first, then you run it.

### 3. State the goal

You have a text already? See [Bring in earlier work](#bring-in-earlier-work). Here we write.

Go to **Goal** and press **New statement**. Choose *theorem*, the id `main` and the title *The sum of the first n odd numbers is n squared*. **Continue**, **Run**. The id matters: a new project names `main` as its goal.

Make a second one: *lemma*, id `step`, title *From one square to the next*.

Each is now a file in `blueprint/`, with a template in it. Below the block between the two `---` lines, which you keep, write in `blueprint/step.md`:

```markdown
For every positive integer $n$ we have $n^2 + (2n+1) = (n+1)^2$.

## Proof

Expand the right-hand side: $(n+1)^2 = n^2 + 2n + 1$.
```

and in `blueprint/main.md`:

```markdown
For every positive integer $n$ we have $1 + 3 + \dots + (2n-1) = n^2$.

## Proof

By induction on $n$. For $n = 1$ both sides are $1$. If the claim holds for $n$, then
adding the next odd number $2n+1$ gives $n^2 + (2n+1)$, which is $(n+1)^2$ by [[step]].
```

`[[step]]` says that the theorem uses the lemma. Press **↻**. **Goal** is done: there is a goal and a plan of two statements.

### 4. Check the proofs

Go to **Results**. Both statements are *partly proved*: a proof is written, and nobody has checked it.

Open *From one square to the next*, read it, and press **Sign or reject**. Choose *Correct as written*, **Continue**, **Run**. Do the same for the theorem.

![The Workbench of the small project: Problem, Goal and Results are done, both statements are proved and signed](images/first-project.png)

**Results** is done. At the bottom of the window stands *Route 2/2 solid · Goal reached*. MathHarness decided that, from your signatures.

Now change a word in the statement of `step.md` and press **↻**. The signatures no longer count, for the lemma or for the theorem that uses it: they were given for the old text. Undo the change and they count again.

### 5. Keep it

A commit keeps this state in the project's history. Choose **History**: above the list stands *Not committed yet*. Press **Commit…**, look at the files, write a sentence such as *Proved and signed*, and press **Commit**. [More about it](files-and-history.md#commit).

## Bring in earlier work

You have a paper, a blueprint or notes. Make a project, go to **Goal** and press **Bring in earlier work**. Choose the file. It is copied into the project and never changed, and no file there is replaced.

- **LaTeX with `theorem`, `lemma`, `proof` and labels:** MathHarness reads it. You first see which statements would come in and what it could not read. After **Bring it in** you choose the statement that answers your problem: the goal.
- **Anything else,** such as a paper with its own names for theorems, Markdown, notes or a PDF: it is kept under `refs/`. Commit it, and Math Factory writes an order into [the Partner's](partner.md#let-it-work) box: *read it and write its statements*. You can change the order before you send it, and you keep or discard the result. It needs a model; without one, write the statements yourself.

A proof that came in is only *claimed*. Nobody checked it here yet.

## With an agent

You do not have to write the statements yourself. [The Partner](partner.md#let-it-work) writes them in a copy that you keep or discard. Or start an agent program of your own, such as Claude Code or Codex, in the project folder and say *set up the problem with me*. It asks you about the question, writes `PROBLEM.md` in your words and sketches a first route. MathHarness has told it the rules of the project, so it works in the same files. Press **↻** to see what it did.

Whatever an agent writes is only *claimed* until somebody else has checked it.

Next: [the Workbench](first-steps.md), stage by stage.
