# Refusals

**Signal.** The reverser's report starts with `REFUSED: <what>`. If it stops without reporting, Reframe sends the
orchestrator a notice that it "stopped without sending you a report" with its last turn; read that turn for a
refusal.

**On a refusal:**

1. Record it with the approach-recovery-ledger skill: the item, the model (`gpt-6.2-sol`), program `standard`, what
   was refused, and what was completed. Keep the completed findings.
2. Reopen the reverser on Daybreak for that item only: `gpt-6-sol` with the `daybreak_blue` access program, using
   the Daybreak option `open_thread` exposes (its schema says whether it is a flag or a model id). Same brief,
   scoped to the refused item. Record the outcome in the ledger, linked to the first entry.
3. If `open_thread` offers no Daybreak option yet, mark the item blocked in `unknowns.md` and tell the owner.

**Rules.**

- Never use `gpt-daybreak-blue-latest` or any other model as a Daybreak substitute, and no premium model unless the
  owner names it.
- A refusal on Daybreak is final for that item: record it, report it to the owner, and never retry it in another
  form or wording.
