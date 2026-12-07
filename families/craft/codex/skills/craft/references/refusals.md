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
3. If `open_thread` refuses the Daybreak id as unknown, or Daybreak also refuses, try the last candidates, once each,
   same brief, in this order: Gemini (provider `gemini`, `gemini-4-neon`, `reasoning_effort` `low` or `medium`), then
   Claude (provider `claude`, `opus`). Their guardrails differ from GPT's and from each other's, so a GPT refusal
   does not predict theirs either way. Record each attempt in the ledger, linked to the first entry.
4. Reaching step 3 is costly and a sign to check the approach. On an open-source reference the study reads public
   code, so a refusal usually means the item is framed around defeating a protection or reaches past what we are
   building. Say so in the stage report, and tell the owner how the item could be rescoped to the behaviour we need.
5. If no candidate takes the item, mark it blocked in `unknowns.md` and tell the owner.

**Rules.**

- Never use `gpt-daybreak-blue-latest` or any other model in place of Daybreak, and no premium model (Astra, fable)
  unless the owner names it. The candidates in step 4 come after Daybreak, not instead of it.
- A refusal by the last candidate is final for that item: record it, report it to the owner and the Reframe thread.
  Never reword an item to get it past a refusal; a rescope changes what is asked, and the
  ledger records why.
