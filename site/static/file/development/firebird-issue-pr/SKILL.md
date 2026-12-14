---
name: firebird-issue-pr
description: "Draft GitHub issues and pull requests for FirebirdSQL/firebird: summary, exact build, minimal repro tests, Mermaid diagrams, ASD-STE100 English. Use when the user wants to report a Firebird bug or regression, request a feature, or prepare a pull request for the Firebird server."
---

# Firebird Issue & PR Authoring

Create/improve issues & PRs for https://github.com/FirebirdSQL/firebird.
Output: English, ASD-STE100 (Simplified Technical English). Talk to user in their language.

## Core Requirements
1. **Exact Version:** Full server string + build (e.g., `LI-V5.0.3.1683 Firebird 5.0`). Snapshots: date + commit.
2. **Verified:** No invented output/plans/traces. Mark unverified as `NOT VERIFIED`.
3. **Minimal:** Smallest script on a fresh, empty DB. No production data/GUIs.
4. **Structure:** 1–3 sentence summary (what, where, since when). One problem per issue.
5. **Security:** No public issues for vulnerabilities (crashes, bypasses, DoS). Use GitHub "Report a vulnerability".
6. **Privacy:** No confidential data (names, IPs, passwords). Use synthetic data.
7. **Analysis:** Mark as `Hypothesis:`. Use GitHub permalinks for code.

## Workflow
Classify $\to$ De-duplicate (symptom, GDSCODE, `CORE-nnnn`) $\to$ Environment $\to$ Minimize $\to$ Version Matrix (3.0, 4.0, 5.0, 6.0/master) $\to$ Diagram $\to$ Draft $\to$ Self-Check.

## Version & Environment
### Retrieval
```sql
SHOW VERSION;
SELECT MON$ODS_MAJOR, MON$ODS_MINOR, MON$PAGE_SIZE, MON$SQL_DIALECT FROM MON$DATABASE;
SELECT RDB$CONFIG_NAME, RDB$CONFIG_VALUE FROM RDB$CONFIG WHERE RDB$CONFIG_IS_SET OR RDB$CONFIG_NAME = 'ServerMode';
```
`fbsvcmgr localhost:service_mgr user SYSDBA password *** info_server_version` | `isql -z -q`
*Avoid `RDB$GET_CONTEXT('SYSTEM','ENGINE_VERSION')` as it lacks build numbers.*

### Environment Table
| Item | Value |
|---|---|
| Server version | `LI-V5.0.3.1683 Firebird 5.0` |
| Package | release/snapshot(date,commit)/distro/own |
| OS/CPU | |
| ServerMode | Super/SuperClassic/Classic/Embedded |
| Client lib version | |
| Connection | local(xnet/embedded)/TCP/protocol |
| Driver/Version | Jaybird, firebird-driver, .NET, Go... |
| ODS/Page/Dialect/Charset | |
| Non-default settings | `RDB$CONFIG` or config files |

## Testing & Diagrams
- **Primary:** `isql` script creating its own DB. Use `SET LIST ON;` and `SET BAIL ON;`.
- **Output:** Separate "Expected" and "Actual" blocks (Text, SQLSTATE, GDSCODE).
- **Complex/Client:** Python + `firebird-driver` for locks/events; Go for client issues.
- **isql Template:** `set bail on; set list on; create database '...'; recreate table t...; insert...; commit; <failing statement>; drop database;`
- **Mermaid (<15 nodes):** Concurrency $\to$ `sequenceDiagram` | GC/Versions $\to$ `sequence/flow` | Regressions $\to$ `gitGraph/flow LR` | Path $\to$ `flow TD` | States $\to$ `stateDiagram-v2`.

## ASD-STE100 Summary
Procedural $\le$ 20 words; Descriptive $\le$ 25. Active voice, imperative. One word per meaning. Simple tenses. No slang/emotions. Lists for $\ge$ 3 items.

## Templates

### Bug / Regression / Crash
````markdown
### Summary
<1–3 sentences: what fails, conditions, since which version.>
### Environment
<environment table>
### Steps to reproduce
```sql
<minimal isql script>
```
### Expected result
```
<exact output>
```
### Actual result
```
<exact output, error text, SQLSTATE, GDSCODE>
```
### Affected versions
| Version (full) | Result |
|---|---|
| LI-V4.0.6.3221 | OK |
| LI-V5.0.3.1683 | FAIL |
### Diagram
<mermaid block, optional>
### Analysis
Hypothesis: <optional>
### Workaround
<if known>
### Additional data
<relevant firebird.log, PLAN/EXPLAIN, trace, or stack trace>
---
This text was prepared with AI help. I ran the test and checked all results. I take responsibility for this report and welcome constructive feedback.
````
- **Crash:** Add `gdb -batch -ex "thread apply all bt full"`, `firebird.log`, and `gfix -v -full`.
- **Regression:** Last good/first bad build + commit (`git bisect`).
- **Performance:** Data gen script, `SET PLAN/STATS ON`, median results (cold/warm), hardware.

### Feature Request
````markdown
### Summary
### Problem
<use case & limitation>
### Proposed syntax and semantics
### SQL standard
<ISO/IEC 9075 section>
### Other DBMS
<PostgreSQL/MariaDB examples + links>
### Compatibility impact
<ODS, BLR, API, plugins, replication, backup/restore>
### Alternatives and current workaround
### Example
````

### Pull Request
````markdown
### Summary
Fixes #NNNN. <1–3 sentences: what the change does.>
### Cause
<verified cause>
### Change
<what changed, why, and rejected alternatives>
### Diagram
<optional mermaid: before/after>
### Tests
- Verified on: <OS, ServerMode, full build>
- Result: Before (FAIL) $\to$ After (OK)
### Compatibility
<ODS/BLR/API/config/plugin/replication, or "No change">
### Documentation
<doc/ or release notes, or "Not necessary">
### Backport
<target branches>
---
This PR was prepared with AI help. I reviewed all changes and ran the tests. I take responsibility for this contribution and welcome constructive critique during the review process.
````
**PR Rules:** Target `master`. One change per PR. Follow style (tabs, braces). Message: short summary $\to$ empty line $\to$ details + issue #. CI must pass. New SQL features need `doc/sql.extensions/` and QA tests.

## Final Checklist
- [ ] Title: specific, symptom, no "bug/urgent/!!!".
- [ ] Summary: 1–3 sentences.
- [ ] Versions: Full string + build present.
- [ ] Test: Minimal, empty DB, no external deps.
- [ ] Results: Exact and verified.
- [ ] Duplicates: None found or links included.
- [ ] Privacy: No confidential data.
- [ ] Mermaid: Valid, small.
- [ ] Analysis: Hypotheses marked.
- [ ] STE: Rules followed + AI attribution.
- [ ] Security: Handled privately.
