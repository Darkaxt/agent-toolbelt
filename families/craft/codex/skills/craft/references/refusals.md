# Refusals

**Signal.** The reverser's report starts with `REFUSED: <what>`. If it stops without reporting, Reframe sends the
orchestrator a notice that it "stopped without sending you a report" with its last turn; read that turn for a
refusal.

**On a refusal:**

1. Record it with the approach-recovery-ledger skill: the item, the model (`gpt-6.2-sol`), program `standard`, what
   was refused, and what was completed. Keep the completed findings.
2. Reopen the reverser on Daybreak for that item only: `open_thread` with provider `openai`, model
   `gpt-6-sol-daybreak` (`gpt-6-sol` plus the `daybreak_blue` access program, added by the proxy). There is no
   Daybreak variant of `gpt-6.2-sol`. Same brief, scoped to the refused item. Record the outcome in the ledger
   (program `daybreak_blue`), linked to the first entry.
3. If `open_thread` refuses the id as unknown, mark the item blocked in `unknowns.md` and tell the owner.

**Rules.**

- Never use `gpt-daybreak-blue-latest` or any other model as a Daybreak substitute, and no premium model unless the
  owner names it.
- A refusal on Daybreak is final for that item: record it, report it to the owner and the Reframe thread, and never
  retry it in another form or wording.
