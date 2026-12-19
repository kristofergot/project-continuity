# Project Continuity for Codex

[По-русски](README.ru.md) · [Command reference](project-continuity/references/commands.md)

**Pick up at box 9, even if you closed the chat yesterday.**

Imagine checking 17 boxes. You've finished eight. One rule matters more than the count. Nobody can ship anything yet.

A bookmark tells you where you stopped. A good note also tells you what you checked and what you're still waiting for. This skill gives Codex that note.

| When | What happens |
|---|---|
| You say **Save progress** | Codex can record “8 of 17 checked. Box 9 next. Shipping needs approval.” |
| You say **Resume** in the linked chat | Codex reads the note, checks what has changed and continues from the verified step. |
| A second chat starts work in the same folder | It cannot take over the first task just because it is nearby. An explicit handoff is required. |
| An upload may already have finished | The saved operation ID helps Codex check the result before trying again. |

## When is it worth using?

For a short question, skip it. For a task that takes days, a structured checkpoint keeps the goal, decisions, evidence, blockers and next step together. You can look up older decisions without loading every old message. Version checks reject stale writes. Two chats can still edit the same source files, so coordinate those separately.

A small trial on an earlier build used three pairs of fictional tasks. Sending the saved card instead of repeating a long inventory log reduced total input plus output from 131,394 to 125,490 tokens (4.49%). The trial included loading instructions and used a script to call the helper. It did not compare against native Codex summaries or show a speedup. A short summary can cost less.

## Install on macOS

Use Python 3.9+ with SQLite and a local Codex environment that provides CODEX_THREAD_ID. Tested on macOS. The installer assumes the default ~/.codex location. No pip packages required.

```sh
git clone https://github.com/kristofergot/project-continuity.git
cd project-continuity
python3 install.py
```

Start a new Codex session. Try this in a practice folder.

> Use $project-continuity. We have checked 8 of 17 boxes. Shipping needs approval. Save progress and tell me the revision.

Then ask “Resume. Which box is next? Can we ship?” Expect box 9 and no shipping. If the sandbox denies writes, allow only the storage directory through your normal Codex permission settings. Never grant access to your entire home directory for this.

## Optional automation

For automatic selection, add this line to your personal AGENTS.md if desired.

> Use project-continuity for multi-step tasks. Save confirmed milestones and check saved state before resuming. Skip simple questions.

Run `python3 install.py hooks` to **print** local hook definitions. Review and merge the entries into your user hooks.json while preserving existing handlers. Review trust in Codex. Never publish that generated output. It contains local paths. The installer does not edit settings or approve hooks.

SessionStart can supply a reminder or restore a card after compaction. UserPromptSubmit recognizes selected short requests. PreCompact and Stop can warn about a pending step. The agent writes meaningful checkpoints. Hooks alone cannot reconstruct missing work. Event support depends on the Codex build.

For a new chat, obtain its thread ID, authorize the old chat to offer the task to that ID, then ask the new chat to accept the task UUID within ten minutes. See [handoff commands](project-continuity/references/commands.md). An unavailable old chat cannot automatically be replaced.

## Privacy and removal

The helper stores unencrypted SQLite data and backups under ~/.codex/project-continuity outside Git. It makes no network requests. Anything restored into a Codex prompt may reach the configured model provider. Secret filtering is incomplete. Keep credentials, personal details and logs out. Processes under the same OS account are not isolated from each other. Backups on the same disk do not protect against disk loss.

Remove any rules and hooks you added first. From this checkout run `python3 install.py uninstall`. This moves an unchanged installation out of the skills directory and keeps your data. Review backups separately. Run `python3 check.py` for local tests with fictional data and Git.

## Related work

These projects informed the design. Each link highlights a useful idea, not a ranking.

| Project | Idea explored |
|---|---|
| [Session Continuity](https://github.com/r-design-j/codex-session-continuity-skill) | Checkpoint integrity |
| [Planning with Files](https://github.com/OthmanAdi/planning-with-files) | Lifecycle hooks and session isolation |
| [Project Context Orchestration](https://github.com/Zrtt727/project-context-orchestration) | Separate durable facts from active work |
| [Codex Session Handoff](https://github.com/lifang336/codex-session-handoff) | Detect stale state |
| [Project Memory Skill](https://github.com/baihanshan/project-memory-skill) | Maintain a small searchable history |
| [Codex Session Skills](https://github.com/mm-arturo/codex-session-skills) | Cross-check Git on resume |
