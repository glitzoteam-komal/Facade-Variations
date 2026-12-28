---
name: coding-workflow
description: Rules for any coding task in this project - ask clarifying questions first, explain the mathematical logic and the algorithm step by step, and sync changes to GitHub. Use whenever writing or changing code.
---

# Coding workflow

Follow these rules whenever writing or changing code.

## 1. Ask counter-questions first

When asked to do something, ask questions to get a clear understanding **before**
starting. Cover whatever is ambiguous, such as the intended geometry, inputs,
ranges, units and outputs. Wait for the answers.

## 2. Explain the mathematical logic

Explain the maths behind the code: the formulas used, what each variable means,
and why that approach gives the wanted result.

## 3. Explain the algorithm step by step

Describe what the code does as numbered steps, in the order they happen, from
inputs to outputs.

## 4. Sync to GitHub automatically

After changing files, commit and push without being asked:

1. Pull first (`git pull --ff-only`).
2. Review what changed, then stage and commit with a clear message.
3. Push to `origin main` (https://github.com/glitzoteam-komal/Facade-Variations).
4. Report the commit, or say clearly if the sync failed.

Never force-push. Stop and ask if the pull does not fast-forward, or if a file
looks like it holds a password, token or other private data.
