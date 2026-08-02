SELF-HEALING DATA ANALYST

AI Master Class — Notes

A live AI system that queries a real MongoDB database in plain English — and fixes its own bugs when they happen.







1. What Is This? (The Use Case)

A Streamlit app connected to a live MongoDB database. A user types a question in plain English — “Average revenue per city for the last quarter, as a bar chart” — and the system:

Inspects the live database to figure out what fields actually exist (Mongo has no fixed schema)

Has an LLM (Claude) write real pymongo + pandas code to answer the question

Executes that code for real, against live data

If it crashes — reads its own error message, rewrites the code, and tries again (up to 4 times)

The visible product is an answer and a chart. The actual product is the recovery loop — that's what makes this worth a two-day class instead of a five-minute demo.

Who is this for?



2. Why Are We Building This?

Two objections kill most “AI + database” demos on contact. This project exists to answer both, live, instead of arguing about them.



Why MongoDB specifically?

MongoDB is schemaless by design — real documents drift over time. A field like discount_pct can exist on 94% of documents and be completely missing from the rest. Numbers get stored as strings with currency symbols on some records and not others. A hand-written script silently returns wrong numbers or crashes on this. This system samples real data, notices the drift, and adapts — that's the whole reason the database choice is deliberate, not incidental.





3. How It Works (Architecture)

Question  →  Schema Inspector  →  Code Generator (AI)  →  Executor  →  success? →  Answer + Chart

                                                                       ↓ no
                                                        Repairer: error goes back to the AI, try again (capped at 4 attempts)





4. Why Self-Healing, Specifically?

A single-shot AI code-generation pipeline has the same failure mode as a hand-written script: it guesses once, and real data proves the guess wrong. The fix isn't trying to make generation perfect (impossible against unbounded schema variance) — it's treating a runtime crash as information the system can act on.

The mechanism, in six lines



There is no special “fix” function. The exact same generator is called again with an extended conversation — the model reads its own mistake in context and self-corrects, the same way you'd hand a junior engineer a stack trace. Capped at 4 attempts, because an unbounded autonomous retry loop is a real cost and liveness risk, not just a demo nicety.



5. Day-Wise Plan

Day 1 — AI Query Assistant for Live MongoDB  (2 hours)

Goal: the room watches a natural-language question turn into real, executing database code — and watches it crash on real messy data. No fix yet. That's the cliffhanger.



Day 2 — Self-Healing Data Analyst  (2 hours)

Goal: build the repair loop, wrap it in a real backend + UI, be honest about its limits, then prove — live, on a second unrelated database — that none of it was tied to one dataset.



