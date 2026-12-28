# Approach audit: what to check

The brief says "Approach audit" and gives the request, the specification, the plan, the constraints, what
exists and the options the manager rejected. Existing code at the base is reviewed only for whether the plan fits
it, not line by line; code inside the range is audited as usual.

1. Does the plan meet every requirement, and can each criterion actually be
   verified as planned?
   For work based on an original, first open the original and check the list of what
   it offers, then the plan against the list ([originals](originals.md)).
2. Optimal solution: is this the best route to the outcome, or can it be
   improved? Judge the plan itself: its architecture, the order and split of its
   stages, where risk is retired, what gets proven first. If a different set of
   stages, a different design or a different data source would reach the solution
   more reliably or with less rework, say so and lay that route out. The auditor
   may search the web and read public documentation to compare approaches.
3. Which assumptions are unproven (file formats, memory layouts, APIs, platform
   behavior), and what cheap probe would prove each one before the build depends
   on it?
4. Which conditions would a real user hit first that the plan does not cover?

BLOCK means "revise the plan first", with evidence for a better approach or a missing requirement.
