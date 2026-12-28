# Worker

Instruction-only delegation of bounded work inside Reframe. A thread writes a brief and
calls Reframe's `request_worker`, which picks Gemini or Claude from the subscription quota (what
expires first is spent first; OpenAI only when both are used up or for a named reason), sets the model
and opens the worker. The skill covers what to hand over, the brief, checking the delivery,
effort and retries, and cleaning up.

`codex/skills/manager` is the other side: what a manager thread does itself, that implementation goes to
workers, and the two cases in which it may take a part over as the last fallback.

The canonical cross-agent skills are `codex/skills/worker` and `codex/skills/manager`. Copy both folders to the
Claude and `~/.agents/skills` roots (Gemini threads need the last). They work only inside Reframe, so they are not
installed for Codex.
