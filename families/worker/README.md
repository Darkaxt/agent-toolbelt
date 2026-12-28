# Worker

Instruction-only delegation of bounded work inside Reframe. A thread writes a brief and
calls Reframe's `request_worker`, which picks Gemini or Claude from the subscription quota (what
expires first is spent first; OpenAI only when both are used up or for a named reason), sets the model
and opens the worker. The skill covers what to hand over, the brief, checking the delivery,
effort and retries, and cleaning up.

The canonical cross-agent skill is `codex/skills/worker`. Copy that folder to the Claude and
`~/.agents/skills` roots (Gemini threads need the last). It works only inside Reframe, so it is not installed
for Codex.
