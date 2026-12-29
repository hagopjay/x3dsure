# Handbook: being sure about 3D worlds

Ideas, heuristics and frameworks for validation, verification and evaluation. Each points to the code that carries it.

## 1. Four words that are not the same

| Word | Question | Who can answer |
|---|---|---|
| Valid | Does it obey the format? | a schema |
| Meaningful | Do its parts fit each other? | rules across nodes |
| Verified | Are the sums and the logic right? | mathematics |
| Validated | Does the measured world agree? | only a measurement |

A file can pass any one and fail the next. When somebody says "it validates", ask which word they mean.

## 2. A verdict has three values and a strength

- **Pass, fail, unknown.** A check that crashes or runs out of time says unknown. The most dangerous line in any validator is the one that turns an exception into a pass.
- **Opinion, sampled, bounded, certified, proved.** An argument is as strong as its weakest link, so take the minimum and never the average.
- **Say what you cannot see.** Every check here has a field `blind_to`. A list of blind spots is a list of the next checks to write.

*Code: `core`*

## 3. Which tool for which question?

| You want to know | First choice | When that is not enough |
|---|---|---|
| Is the text right? | schema | cross-node rules (`x3d`) |
| Does this field matter at all? | `effect` | a picture with it and without it (`x3d.pictures`) |
| Is this mesh a solid? | count edges (`exact.edge_faults`) | `exact.solid(crossings=True)` |
| Can this logic go wrong? | `states.check` with `together=3` | `states.inductive`, then a proof assistant |
| Do these parts ever touch? | `motion.certify_clear` | larger margins, never more frames |
| Does it hold for every tolerance? | `interval.prove_positive` | cut the range, or simplify the formula |
| Is my solver right? | an invented answer and `solver.converges` | a second program (`relations.agree`) |
| How wrong is this number? | three meshes and `solver.grid_estimate` | a finer mesh |
| Does the world agree? | `measure.agrees` | a better measurement, before a better model |
| Nobody knows the answer | `relations.holds` | experts, and record it as opinion |
| Are my checks any good? | `mutate` and `portfolio` | faults that somebody else planted |

**The ladder of cost.** Run the cheap and general first, the dear and specific last: grammar, meaning, geometry, logic, motion, numbers, the world. `portfolio.order_by_value` finds the order from your own data.

## 4. Heuristics

### On checks

1. **A check that has never failed is untested.** Ship each one with an example that it must reject.
2. **Measure false alarms with the same care as catches.** People switch off a check that cries wolf, and then it catches nothing.
3. **No alarm in 100 harmless edits still allows a rate of 3 %.** Divide 3 by the number of tries (`measure.worst_rate_after_none`).
4. **Two checks that see the same faults are one check run twice.** Look for a different kind of witness, and not for a better copy.
5. **Low overlap is worth more than a high score.** In the film the picture test and the seven checks caught 176 and 207 of 348 alone, and 289 together.
6. **Look for silence.** A field that nothing reads is legal in every schema. In the Fault Court, unread fields were the largest group that earlier checks had missed.
7. **Ask who is there.** Is there a viewpoint that sees it, a listener who hears it, a light that reaches it, a hand that touches it?
8. **An outlier among siblings is worth a look.** Three legs of one length and one of another needs no knowledge of tables.
9. **Prefer a doubt to a guess.** If an author could have meant it, report a doubt.

### On geometry and motion

10. **Round lengths, never decisions.** "Which side?" must be exact, or the program will contradict itself.
11. **Touching is a case, not an accident.** My first exact test for a skin through itself missed contacts at edges and corners. A test in this library found that.
12. **More frames are not proof.** Certify with a gap and a top speed: nothing can touch for (gap / speed) seconds.
13. **A certificate is about the model.** The film's first certificate left out the joint housings. It was right about an arm that did not exist.
14. **Say which body, which motion and which margin** every time you write "no collision".

### On logic

15. **Ask for safety and for progress.** A machine that is switched off passes every safety rule.
16. **Let events share an instant.** X3D leaves their order open, and the film's second controller was safe only when they came one at a time.
17. **Random clicking finds shallow bugs.** In the robot example, 50,000 random moments with one event each found nothing. The checker let events share an instant and needed two moments.
18. **When you mend one trap, run it all again.** In the game example the second trap appears only after the first is gone.

### On numbers

19. **Do not ask how small the error is, ask how fast it shrinks.** A wrong solver can be accurate to six digits.
20. **Verify before you validate.** Otherwise two mistakes can cancel, and you will call that agreement.
21. **State the required accuracy before you look at the data.**
22. **If the error bar is too wide, the answer is unknown.** Improve the measurement and leave the model alone.
23. **Misses that all lean one way are a wrong law**, even when each is small.
24. **Always try a rival model.** A test that every model passes says nothing.

### On people and AI that build

25. **The one who proposes may not be the one who checks.**
26. **Errors compound.** At 95 % a step, half of all chains are broken after 14 steps. With checks that catch 90 %, it takes 132. This assumes independent errors, and real ones cluster.
27. **A refusal should say where, when and which way out.** In the film's repair test the median fell from 55 tries to 12 to 1. A counterexample that pointed the wrong way needed 1,360.
28. **Test the judge.** One that likes everything is right 80 % of the time if 80 % of the work is good, and it catches nothing (`gates.test_the_tester`).
29. **Shrink before you explain.** Nobody can read a 4,000-line counterexample (`loop.shrink`).
30. **If an agent gives the same refused answer twice, stop.** Change the question or the agent.

### On light

Learned while building the court (`COURT.md`):

- **A file can be perfect and show the wrong thing.** Two editions of one product share a name and a number. Only a picture tells them apart.
- **A picture needs an error bar before it may accuse.** A splat looks like the truth and is a guess. Ask photographs that did not teach it how far it is off, and carry that with every pixel.
- **Never compare engines pixel by pixel without asking where the camera is.** Two of five engines level the horizon, so one of five cameras looked from the other side. Read as colours, that would have blamed the paint.
- **Shoot after the camera has settled.** My first pictures of one engine were taken in mid-jump, and its bad marks were mine.
- **White on white bites.** An outline cut from a white label before a white wall has a hole, and the carved shape has one too. The photographs know the depth: ask where each patch looks the same to all of them.
- **Print has a ceiling.** White paint can return more than the fitted lamps give it. Leave room, or the repair is darker than the photograph.
- **Unknown is a result.** Small print on a bottle was beyond the bars. The court said so and did not guess.

## 5. The flywheel

```
build ──> check ──> escape found ──> what kind of fault is it? ──> new rule
  ^                                                                  |
  |                                                                  v
  └── kept rules join the suite <── trial on unread faults and harmless work
```

1. **Collect escapes.** Every fault that got past the checks is raw material.
2. **Name the kind, not the case.** "The hall lamp is off" is a case. "A light at 0 that nothing can turn up" is a kind.
3. **Hold back faults that you do not read.** Without them you cannot tell learning from memory.
4. **Try the rule on harmless work.**
5. **Write the result down, refusals included.** *Code: `ledger`.*
6. **Retire a rule** when nothing depends on it any longer (`portfolio.alone`).

### What one real turn showed

I read what the checks missed on six Fault Court sets and wrote nine new checks. On the sets I had read, the total rose from 86 to 109 of 120. On two sets I had not read, it rose from 17 to 18 of 36.

- **The held-out number is the only honest one.** The score on known faults measures reading.
- **A flywheel learns in the direction of its food.** The faults I had read were mostly about structure and looks. The unread ones were mostly about behaviour and scripts. Coverage needs a list of kinds, and not only more cases.
- **Quiet is not useless, for a while.** Seven of the nine caught nothing new and gave at most one false alarm in 196 healthy files. They stayed on trial.

### What the second turn showed

The next faults were all about behaviour: 168 of them, planted in 28 new scenes. The file checks caught 7 of the 87 that were held back. Eight checks that *play* the scene brought that to 46.

- **To judge behaviour, make it behave.** Reading a file shows what is wired. Only playing it shows what happens the second time, or on a slower machine.
- **Two checks were retired.** `hinge` and `grid` caught nothing in any set, not even the fault each was written for.
- **Same author, weaker proof.** One person wrote the faults and then the checks. A set by somebody else is still missing.

### How many faults did nobody find?

Two independent reviewers let you estimate it from their overlap (`portfolio.hidden`). On the broken room, schema and semantic checks together found 66, and the estimate for the total was 81. The true number was 132. Checks share blind spots, so this estimate runs low. Use it as a floor.

## 6. Frameworks

### The seven questions, for any review

1. Is it allowed? 2. Do the names fit? 3. Is the shape real? 4. Is every order safe? 5. Is every instant safe? 6. Are the sums right? 7. Does the world agree?

Then the eighth: **does it matter to anybody who is there?**

### A claim tree

Write the claim you want to make. Under it, write what must be true. Go on until each leaf is a verdict. Then list the gaps and the assumptions. *Code: `assurance.Goal`.*

### Evidence that travels

Put the verdict in the file, beside the node it is about, with a fingerprint of that node. When the node changes, the evidence goes stale by itself. If a converter drops it, that is visible too. *Code: `assurance.stamp` and `assurance.fresh`.*

### A checklist before you say "verified"

- [ ] Which of the four words do I mean?
- [ ] How strong is the weakest link?
- [ ] Has each check been seen to fail?
- [ ] What did I leave out of the model?
- [ ] Was the acceptance limit written down before the result?
- [ ] How many harmless cases passed?
- [ ] Does the evidence belong to this version?
- [ ] What would change my mind?

## 7. By field

| Field | Checks that pay first | Trap to know |
|---|---|---|
| Simulation | observed order, conserved quantities | a pretty picture from a wrong scheme |
| CAD | solid, handles, tolerance proofs | the nominal part is fine and the real ones are not |
| CAE | error bar, claim against a new solve | a number without units, load or method |
| Games | goals that can be lost, races | playtesters do not try the stupid thing |
| Robotics | certified motion, safety and progress | bodies that were left out of the model |
| Architecture, BIM | clear widths, even risers, things that float | a rule without its clause number |
| Construction | every order that the plan allows | the plan is only one of them |
| USD, Blender, converters | round trips, relations | what was lost on the way is not in the file to be checked |
| Geospatial | units, axis order, camera distance | latitude and longitude exchanged can both be plausible |
| AI agents | gates, full feedback, judges with planted faults | a judge that shares the builder's blind spots |

## 8. Where to go next

- **Feed the flywheel with faults that somebody else planted.** 41 of the 87 held-back behaviour faults still get through.
- **Say what was meant.** A wrong constant or a wrong sign is invisible as long as nothing in the file states the intention.
- **Carry evidence into USD** and see which importers keep it.
- **Test the tests.** Mutate this library's own code and see whether its test suite notices.

## Sources

- X3D 4.0 on the order of events: [ISO/IEC 19775-1, clause 4.4.8.3](https://www.web3d.org/documents/specifications/19775-1/V4.0/Part01/concepts.html)
- Flashing light: [WCAG 2.2, criterion 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)
- Shrinking a failure: [Zeller and Hildebrandt, Simplifying and Isolating Failure-Inducing Input](https://www.st.cs.uni-saarland.de/papers/tse2002/tse2002.pdf)
- Error bars from meshes: [NASA, Examining Spatial Grid Convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)
- Testing without an answer: [Chen and others, Metamorphic Testing: A Review of Challenges and Opportunities](https://i.cs.hku.hk/~tse/Papers/2010s/hlmtCSUR.html)
- Galileo's data: [folio 107v](https://www.imss.fi.it/ms72/HTML/F107_V/F107_V.HTM)
- From memory, not looked up again: Shewchuk on robust predicates (1997), Wald on sequential tests (1945), Chapman on capture and recapture (1951), Wilson's interval (1927), ASME V&V 20
