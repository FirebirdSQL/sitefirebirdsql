---
title: "Use the AI skill for Firebird issues and pull requests"
date: 2026-12-14
summary: "Do you use AI to write an issue or a pull request for Firebird? Give the AI the Firebird skill first."
---
More and more issues and pull requests for Firebird are prepared with AI help.
To make them useful for the developers, we published a **skill for AI assistants**:
[AI Skill for Issues and Pull Requests](/en/ai-skill-issues-prs/).

**If you use AI to write an issue or a pull request for Firebird, use this skill.**

With the skill, the AI:

- gives the exact server version and build;
- makes a minimal test script that creates its own empty database;
- shows the expected result and the actual result;
- checks the problem on Firebird 3.0, 4.0, 5.0 and 6.0;
- writes in Simplified Technical English (ASD-STE100);
- marks hypotheses and data that you did not verify;
- keeps security problems out of public issues;
- adds a line that says the text was prepared with AI help.

On the [skill page](/en/ai-skill-issues-prs/) you can download the skill as a Markdown file (`SKILL.md`)
or copy it to the clipboard. The skill works with Claude Code, with agents that read an instruction file
(`AGENTS.md` and similar), and with chat assistants such as ChatGPT and Gemini.

You are responsible for the report: run the test yourself and check all results before you submit.

See also: [Issue Tracker](/en/issue-tracker/), [Firebird on GitHub](https://github.com/FirebirdSQL/firebird).
