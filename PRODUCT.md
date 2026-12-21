# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Developers and students opening an unfamiliar public GitHub repository who need to understand where something is implemented or why it changed, without reading the whole codebase. Secondary audience: recruiters evaluating the project through its website and repository.

## Product Purpose
GitContext lets a user paste a public GitHub repo URL, index its code, README, and commit history, then ask questions in plain English. Answers cite the exact files, line ranges, and commits behind them so the user can verify instead of trusting the model. Success is a working website demo that makes that mechanism obvious in the first screen.

## Positioning
Code is chunked by meaning (functions, classes, declarations, headings) rather than by fixed size, and commits are indexed as their own chunks, so both "where is this handled?" and "why was this changed?" are answerable from evidence. Hybrid semantic + keyword search finds code by meaning and by exact identifier.

## Operating Context
A single-page web app used on desktop first: paste repo URL, watch indexing status, ask questions, click citations to open the exact lines on GitHub. The owner chose a website only, not a browser extension.

## Capabilities and Constraints
- Public GitHub repos only; private-repo support is not built yet.
- Secret files (`.env`), dependencies, lockfiles, and oversized files are never indexed.
- Answers work without an LLM key (ranked cited locations) and with one (written answers).
- Users create accounts (name, email, password) and can save their own LLM API key in Settings so written answers are billed to their key; keys are encrypted at rest and never returned to the client.
- The website has Chat, About, and How to use pages; chat is a chat box with citation chips, no evidence side panel; the page itself does not scroll (chat scrolls internally, scrollbars hidden).
- Not deployed yet; no live-demo claim until deployment.
- Incremental sync re-indexes only changed files and new commits.
- Do not mention the owner's other projects in this codebase, docs, or examples.

## Brand Commitments
Name: GitContext. Plain, direct language; brief explanations in points. Simple UI with a good color palette. Honest claims only: implemented-and-tested vs implemented-but-not-live-tested stays distinct.

## Evidence on Hand
Working MVP scaffold in this repo (backend + frontend), 10 passing unit tests, and a verified end-to-end indexing run with cited answers. No testimonials, user counts, or deployment metrics exist; do not fabricate them.

## Product Principles
- Evidence over assertion: every answer shows its sources.
- The mechanism is the demo: show indexing, search, and citations working, not marketing claims.
- Simple first screen: one clear action (paste a repo URL), then chat.
- Honest status: indexing state and errors are always visible.

## Accessibility & Inclusion
Readable contrast, keyboard-usable chat input and citation links, and layout that adapts to mobile widths.
