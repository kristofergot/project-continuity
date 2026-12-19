# Command reference

Use a JSON object on stdin, up to 64 KiB. Empty requests use {}. Requires the actual CODEX_THREAD_ID from Codex. Use one task per chat. All examples use fictional data.

## Start

- lookup takes {"root":"local:demo"}. Use a canonical Git common directory or a confirmed project root or alias.
- project creates a missing project with {"name":"Demo","root":"local:demo","facts":"Practice only"}. Keep the project UUID.
- list takes {"project":"UUID"} and returns up to 30 task names and IDs. Closed tasks disappear from this list after 90 days.
- start takes {"project":"UUID","name":"Inventory","copy":"shelf-A","state":{"goal":"Check ten boxes","stage":"Count","percent":0,"basis":"None checked","next":"Check box one","approvals":"No shipping"}}. Use the specific working tree or environment for copy.

## Read

- resume returns a compact card. If pending, check what happened since the last save. If open contains IDs, inspect read before acting.
- read returns the latest snapshot or accepts {"rev":1}. On corruption stop and verify an earlier revision and the external state.
- facts reads project facts. history accepts {"query":"box","before":8} for up to five matching revision headers before that revision. Both filters are optional.

## Update

Include task, rev and gen from resume for each write below. Read again on conflict. Never retry a stale write blindly.

- mark flags an unfinished step. save also takes reason and patch, e.g. {"reason":"Counted","patch":{"percent":30,"basis":"Three checked","next":"Check box four"}}. Re-read resume after a write.
- Keep goal unchanged. Other optional string fields include steps, plan, decisions, constraints, done, checks, issues, changes and approvals. Each string is limited to 2000 bytes, the card to 4 KiB and the snapshot to 32 KiB.
- patch.operations merges complete entries by ID. Example {"op1":{"id":"op1","environment":"demo","action":"count","expected":"ten","status":"intent","external":"-","verification":"-"}}. Start with intent. Subsequent states include running, unknown, verified and failed. Include evidence for verified. Terminal records cannot be reopened.
- update-project also needs project_rev and complete replacement facts. close requires 100 percent and no open operations.
- offer also takes dest, the approved new thread ID. The destination calls accept with task and copy within 600 seconds. cancel revokes an offer. No forced takeover.

## Backups

backup makes a separate checked SQLite copy. Automatic daily copies start after a checkpoint exists. Review retention manually. Restore only from verified copies with the owner's consent. A restored snapshot cannot prove an external action did not take place.
