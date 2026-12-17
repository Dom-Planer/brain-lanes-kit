---
id: "cmd-first-principles"
aliases: ["cmd-first-principles", "first-principles", "fp"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that rebuilds a plan, price, claim or belief from what is actually true instead of from habit or analogy."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Flag reasoning by analogy, state the real function, break it into parts with real numbers, tag every assumption, and name the cheapest test that could prove the plan wrong."
created: "2026-12-11"
---

# /first-principles <plan, price, claim or decision>

Take the target (the argument, or the plan in context) and rebuild it from what is actually true. Read real
numbers from your data first (spreadsheets, sales reports, boards). Never fill a gap with an average and call it a fact.

## Steps
1. **Tells.** Quote each place the target reasons by analogy: "that's how it's done", "everyone does it", "it
   has always been this price", one rule for a mixed set of products, reasons that run out. None: say so.
2. **Function.** One line: what outcome is this actually for?
3. **Parts and floor.** Break it into parts with costs or quantities. Where a price exists, give the floor (the
   cost if the assembly were free) and compare. Skip when nothing is priceable.
4. **Assumptions.** Each one tagged recorded, inferred or verified, with the source. Flag any that hold for one
   product, supplier or month only.
5. **Hard to vary.** State the explanation that makes the plan work. Which detail, if changed, breaks it? If the
   details can be swapped freely, it is not an explanation yet.
6. **Rebuild.** The version built only from verified parts.
7. **Cheapest refutation.** The fastest, cheapest test that could prove the rebuild wrong (one product, one
   week, one order) and what result would kill it.

## Output
Verdict first (does the original survive?), then one line per step. Go long only when asked.
