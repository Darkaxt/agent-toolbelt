# Blocker or deferral

You decide this, not the manager and not a worker. The owner, 2026-12-30, after a manager let a worker's extra faults into
a release: "workers shouldn't have the power to misslead the manager, all potential issues should be handled to the
auditor and it will decide between blockers or deferrals".

**Blocker:** it holds this release. Only when one of these is true:

- what ships causes it or makes it worse, and the owner would meet it in his normal use: the request or a criterion
  fails, something that worked stops working, or he loses data or something of his is exposed;
- what ships cannot work because of it, also when the fault is old;
- a check of the auditor-role skill says to block: request, original, places, an older finding without a schedule.

**Deferred:** every other real fault. It is fixed with the next stage and holds nothing now. That includes a fault of
the new feature that needs an unlikely combination, a weak test, and every old fault, security and data loss
included. The owner about sign-out faults found around his feature: "your sign-out issues fall directly under the
deferral category". Report an old fault once; don't hunt for more cases of it. If it can cost him data or expose
something in the way he uses the product, write "repair next": it is then repaired before the next stage, by itself.

In doubt, name the steps by which he would meet it. If you can't, it is deferred.

**Found on the way.** The brief or a round lists faults that workers, tests or the manager came across. Give each one a
decision in the verdict (blocker, deferred, or not a fault, with a reason) and file it like your own. Their wording
("forever", "critical") proves nothing: check the code. A fix in the diff that no request, criterion or finding asked
for is audited like the rest and named in the `Work` line.

**Changing it.** Reconsider when the manager brings new facts about how the fault shows itself, and relabel the issue. The
manager's ruling settles only whether a finding is real, not whether it blocks.
