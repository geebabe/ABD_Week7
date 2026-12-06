# Week 7 Written Conceptual Reflection (10 points)

Write concise, direct answers (3–5 sentences each) connecting your observations from D1–D4 and H1–H3 to database mechanisms.

---

## Question 1 (3 points) — D2 Schedule & Conflict Serializability
Why is the **D2** naive `READ COMMITTED` schedule (`R1(A), R2(A), W1(A), W2(A)`) **not conflict-serializable**, even though both `T1` and `T2` commit without database errors or `CHECK` constraint violations? Briefly connect your answer to the precedence graph and explain why relative SQL updates (`balance = balance - amt`) fix a single-row lost update under PostgreSQL `READ COMMITTED` yet still cannot enforce cross-row invariants.

*Your answer:*


---

## Question 2 (3 points) — Precedence Graphs vs. Waits-For Graphs
How do the nodes, edge direction, and meaning of a cycle in **H2**'s waits-for graph (`waiter -> blocker`) differ from **H1**'s conflict precedence graph (`Ti -> Tj`)? Why is a blocking edge alone (without a cycle) not a deadlock?

*Your answer:*


---

## Question 3 (4 points) — Reverse-Order UNDO & PostgreSQL Recovery
In **H3**, why must `UNDO` replay before-images of an uncommitted transaction in **reverse LSN order** rather than forward order? Contrast H3's simplified STEAL/NO-FORCE UNDO+REDO model against (a) real PostgreSQL 16 crash recovery and (b) full ARIES.

*Your answer:*
