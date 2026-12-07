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
3. If `open_thread` refuses the Daybreak id as unknown, or Daybreak also refuses, stop and check the approach before
   anything else. An open-source reference is public code read as source: a refusal there usually means the item is
   framed around defeating a protection, or reaches past what we are building. Rescope the item to the behaviour we
   need from the public source, record why in the ledger, and continue with the rescoped item on `gpt-6.2-sol`.
4. Only if the item still cannot be done that way, use the last candidates, once each, same brief, in this order:
   Gemini (provider `gemini`, `gemini-4-neon`, `reasoning_effort` `low` or `medium`), then Claude (provider `claude`,
   `opus`). Each is likely overkill: record the choice and its reason in the ledger and the stage report.
5. If no candidate takes the item, mark it blocked in `unknowns.md` and tell the owner.

**Rules.**

- Never use `gpt-daybreak-blue-latest` or any other model in place of Daybreak, and no premium model (Astra, fable)
  unless the owner names it. The candidates in step 4 come after Daybreak, not instead of it.
- A refusal by the last candidate is final for that item: record it, report it to the owner and the Reframe thread.
  Never reword an item to get it past a refusal; rescoping in step 3 changes what is asked, and the ledger records why.
