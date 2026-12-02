# Build journal

A running record of *how* auditor gets built, kept as raw material for posts on my portfolio site. Newest entries at the bottom. First person, concrete: what happened, what I decided, and why.

Candidate series: *"Learning Python by building an AI agent, spec first"*. A .NET developer's view of Python, and what it takes to make an LLM's output trustworthy.

---

## 2026-12-02: Session 1, from an idea to a first spec

**Why this project.** I wanted to learn Python for AI development, and I wanted something I could show, not a tutorial. The first sketch reused data I already had; I said it didn't have to be. The idea we landed on is close to what I'm doing at work right now, using Claude to find long-standing issues in a codebase, rebuilt as an open-source agent with one rule taken from JobFit: **the model writes, a dumb check reads.** Every finding has to quote the code it's about, and plain code checks the quote is really there.

**Same playbook as JobFit.** I asked for my usual workflow rather than a one-off plan, so session 1 is setup only: repo, CLAUDE.md, plan, architecture, six seeded ADRs, a review checklist and spec 001 as the pilot. No code until I approve it.

**Differences from JobFit already:**
- **Paid model, with a cap.** JobFit refused paid AI. Here the model *is* the subject, so it's the Claude API with a Console spend limit, and every live call needs my OK with a cost estimate first.
- **Learning mode.** Every report gets a "Python notes" section mapping what was used to its C# equivalent.
- **The eval is the centrepiece.** Sample repos with planted bugs and an answer key, so "is it any good?" has a number.

**Machine check before the spec:** `gh` logged in, gitleaks and Node installed, but **no uv and no real Python**: `python` is the Windows Store stub. That became Q1 in spec 001 rather than an assumption.

**Blog angle:** starting a Python project as a .NET developer: what the equivalents of `dotnet new`, NuGet, `TreatWarningsAsErrors` and nullable reference types turn out to be (uv, PyPI, pytest's `filterwarnings = error`, strict pyright).
