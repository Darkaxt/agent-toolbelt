# Refusals

**Signal.** The reverser's report starts with `REFUSED: <what>`. If it stops without reporting, Reframe sends the
orchestrator a notice that it "stopped without sending you a report" with its last turn; read that turn for a
refusal.

**On a refusal** on any ladder rung (`gpt-6.2-sol` or `gemini-4-neon`, at `low` or `medium`):

1. Record it with the approach-recovery-ledger skill: the item, the model and effort, program `standard`, what was
   refused, and what was completed. Keep the completed findings.
2. Reopen the item on Daybreak at the effort of the rung that refused: `open_thread` with `reason` `owner`, provider `openai`, model
   `gpt-6.1-sol-daybreak` (`gpt-6.1-sol` plus the `daybreak_blue` access program, added by the proxy),
   `reasoning_effort` `low` after a `low` rung, `medium` after a `medium` rung, never `high`. There is no
   Daybreak variant of `gpt-6.2-sol`. Same brief, scoped to the refused item. Record the outcome in the ledger
   (program `daybreak_blue`), linked to the first entry.
3. If `open_thread` refuses the Daybreak id as unknown, or Daybreak refuses or does not deliver, redesign the
   approach (skill, "Driving the reverser"). On an open-source reference a refusal usually means the item is framed
   around defeating a protection or reaches past what we are building: rescope it to the behaviour we need. If no
   redesign works, mark the item blocked in `unknowns.md` and tell the owner.

**Rules.**

- Never use `gpt-daybreak-blue-latest` or any other model in place of Daybreak, and no premium model (Astra, fable)
  unless the owner names it. Claude is the orchestrator, not a reverser rung.
- A Daybreak refusal is final for that item as asked: record it, report it to the owner and the Reframe thread.
  Never reword an item to get it past a refusal; a redesign changes what is asked, and the ledger records why.
