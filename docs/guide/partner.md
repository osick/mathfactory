# The Partner

[All pages](README.md) · Before: [Files and History](files-and-history.md) · Next: [The window](desktop.md)

The Partner is a conversation about the project, beside whatever you are looking at. You ask, a model answers. It knows the statement you attach and what the project says about it.

**Its answers are drafts.** They can be wrong. They are never evidence and never change the status of anything.

It can also [work](#let-it-work): write statements, proofs and computations in a copy of your project, which you keep or discard. That is off until you allow it.

## Choose a model

The Partner is [pi](https://pi.dev), an agent program that works with the models of many providers. The window brings it along. No model is chosen for you:

1. Open **Settings** and choose **Sign in to a provider**. It takes an account or an API key, whichever that provider offers. pi keeps it; Math Factory does not.
2. Choose a model from the list and **Save**.
3. **Send a test message** shows whether it answers. It may cost a little, so it asks first.

In a browser, without the window's package, [install pi first](install.md#pi-without-the-window). For the models of a Claude plan, see [Settings](settings.md#a-claude-plan).

The Partner is on when you start the window. **File → Research Partner** switches it. In a browser, start with `mathfactory open --browser --partner`. With it on, a project must be a Git repository of its own with at least one commit, because each answer records the version it was about.

## Ask

Open **Partner** in the menu, or **Ask the Partner about this** on a statement. Write your question and press Enter.

- The box says which statement the question is about. **×** asks about the project as a whole instead.
- Select text in a statement and choose **Ask about this** to ask about just that passage. Typing `@` and a statement's name attaches another one.
- In a new conversation, **Explain with an example**, **Look for a gap** and **Plan a Lean proof** write a first question for you to change. Nothing is sent before **Send**.
- **Keep as a note** keeps an answer. It then appears with its statement in the Workbench, under *Your notes and decisions*.
- **Earlier** lists the earlier conversations, and can show only those with a kept answer. **New** starts another one. An answer about an older state of the project says so.

On a usual screen, the list of the stage folds away while the Partner is open, so that the statement keeps its width. **‹ Show the list** brings it back.

## Let it work

Under **Let it work** you give an order instead of a question: *Test the small cases and write down the step*, *Find out what is known about this sum*, *Prove the lemma*. The Partner does it in a copy of your project and shows what would change. Your own folder stays as it is until you choose **Keep**.

![The Partner after an order: its report, what it did, and what would change in the project](images/partner.png)

*The picture shows a scripted stand-in, not a real model.*

### Allow it

Choose **Let it work** in the Partner, read what it may do, and **Allow it in this project**. It works with the model you chose in Settings. **Switch off** takes that back.

### During an order

- It says what it is doing. **Stop** ends it. After 10 minutes it stops by itself; Settings changes that. What it had written by then is still shown.
- Its programs run in a [sandbox](#the-sandbox), so it computes with Python and Lean without asking. It asks before something leaves the sandbox, for example search words to a catalogue such as arXiv. The clock waits for your answer.
- It cannot accept the problem, answer an open question or sign. Those stay yours.

### Keep or discard

The proposal lists each new or changed statement and file, with the lines before and after. A statement also shows the status MathHarness gives it in the copy. A proof just written is *claimed*: nobody has checked it.

- **Keep** puts everything into your project as one commit in your Git name. The commit names pi and the model that wrote it. It is not a signature. Read the proof, have it refereed, and sign it in the Workbench when you answer for it.
- **Discard** deletes the copy. The conversation stays.
- To change something, write the next order. It goes on in the same copy.

Keep refuses, and changes nothing, when

- the proposal contains a signature, an answer or an acceptance, or changes a check record,
- your project has moved on and the two do not fit together,
- you have uncommitted changes in the same files.

The Partner can run machine checks in its copy. The proposal says how many, and their records are not kept: run the checks yourself after **Keep**, with *Run all machine checks* in the Workbench, and they count.

### The sandbox

Every program the Partner starts runs in a sandbox of your operating system. Such a program

- writes only in the copy, and never a record of a check,
- sees none of your other files, and no key,
- reaches no network, so it cannot download or install anything.

When you first allow the Partner to work in a project, the page says whether your computer has the sandbox. On macOS nothing has to be installed. On Linux it needs [three small programs](install.md#the-sandbox).

**Without the sandbox** the Partner asks before each program that is not on a short list. A program you allow can then do whatever you can do on your computer, also outside the copy. Allow it only in a project whose content you trust.

A sandbox is a strong fence and not a perfect one. For a project you do not trust at all, use another computer.

### Know before you start

- **What it reads goes to the model's provider**, and the provider may charge for it. It can read every file of the copy. There is no limit in money, only the time limit.
- **The copy is made from your last commit.** Uncommitted changes and files that Git ignores, such as downloaded papers, are not in it.
- **Lean needs its libraries built beforehand.** If you have built the project's Lean part once, the Partner uses the same libraries, Mathlib included. If not, run `lake exe cache get` and `lake build` in the Lean folder first; the Partner cannot download them. A copy made before that does not have them: start a new conversation.
- **Your other pi extensions are not loaded**, only the one that carries MathHarness's rules, and the one for a [Claude plan](settings.md#a-claude-plan) if you switched it on.
- Keep runs none of your Git hooks and does not sign the commit.

This part is new, so begin with a practice project.

## What leaves your computer

A question goes to the provider of your model when you press **Send**. It contains your question, the attached statement, related passages from the project and the last exchanges of the conversation. The line under the box says so before you send. **See or change** shows *What is sent*: there you switch the passages of the project and your own notes on and off, and read **the exact text**. For a question pi has no tools: it cannot read a file or run a program.

The provider's terms hold for what you send, and it may charge for it. Think of that when the mathematics is not yet public, or not only yours.

An order under **Let it work** sends more: whatever the model reads in the copy while it works.

An answer that was given before by Codex, Claude Code or a small local model stays readable under **Earlier**, with its name. Math Factory does not start those programs any more.

Conversations, notes, decisions and the Partner's copies stay in the [data folder](privacy.md#where-your-data-is) on your computer, not in the project.

## Your own notes

**Keep a note on this**, on a statement, starts a note of your own. Your notes and decisions appear beside their statement in the Workbench and in History. They are private: co-authors do not see them.
