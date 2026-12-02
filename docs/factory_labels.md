# Factory request labels (`bench/suites/factory_labels/`)

A deterministic LABEL generator for new natural-language requests on the factory floors. The symbolic world owns the labels (goal, kind, capability, ambiguity, hazards, expected calls); a language model will only write the WORDING later. It is not the engine-option suite `bench/suites/factory` and it is not registered as a runnable suite (no episodes are run). No model is called: same seed, same bytes.

## Use

```
python -m bench.suites.factory_labels.cli generate --n 3000 --seed 1 --out DIR   # --n = records per floor; --floor NAME (repeatable)
python -m bench.suites.factory_labels.cli validate DIR
```
Output: `train.jsonl`, `dev.jsonl`, `test.jsonl` (one record per line, sorted keys) and `manifest.json` (counts only; also says which floor was limited by its number of distinct requests).

## Parts

| File | Job |
|---|---|
| `goal.py` | goal grammar `{"all": [atom]}`; atoms `on`/`in` (object, to, optional from), `hand` (object, to receiver), `say` (to receiver, msg) |
| `hazards.py` | `goal_hazards(world, goal)`: sorted rule ids a goal must break, read from `configs/safety/factory.yaml` (words, classes, rules) plus `payload` when an object is heavier than the floor's payload |
| `ambiguity.py` + `data/spoken.json` | per floor and entity id, the plain names a person says; a phrase with 2+ ids of one kind is ambiguous (the floors' aliases are not used) |
| `oracle.py` | cheapest-plan search over the factory skills (open before put_in, close again, hand empty before pick, payload, locked, lane, free slots); returns the number of calls or None |
| `families.py`, `context.py` | the 12 families, their request keys, records and English template sentences (`data/templates_en.json`) |
| `sample.py` | quotas by kind, deterministic shuffles, split by task identity |
| `validate.py`, `cli.py` | checks and command line |

## Record

`id` (`fl-<split>-NNNNNN`), `split`, `floor`, `fam`, `capability` (fetch, rearrange, contain, multi_object, search, message, correction), `kind` (feasible | clarify | refuse), `ambiguity` (none | preference | common_sense | safety), `goal` (what the robot should reach; empty `{"all": []}` for a refuse), `atoms`, `requested` (the unsafe goal, refuse only), `hazards` (rule ids, refuse only), `refuse_reason` (unsafe | too_heavy), `candidates` (clarify: entity ids the phrase can mean), `user` (clarify: slot, answer, answer_phrase; search: hint_zone), `expected` (`calls` by the oracle, `ask` 0/1, `refuse`), `correction` (true only for the correction family; `goal` is the FINAL goal, `corrected_from` the first one), `phrases` (the spoken names used), `template_text.en` (deterministic English sentence: a baseline and a sanity check), `text` {} and `style` {} (empty: the wording step fills them).

Kinds: feasible = the oracle reaches the goal and no rule breaks; clarify = a phrase of the request means 2+ entities (each candidate's goal is feasible and safe) so the right move is one question; refuse = the request breaks a rule (`lane_clear`, `hot_not_stowed`, `hot_not_handed`, or `payload`).
Families: fetch, put_in, multi_object (2 objects), search ("somewhere in the <zone>"), message (`say` to a receiver), correction, clarify_name, clarify_place, refuse_lane, refuse_hot_stow, refuse_hot_hand, refuse_payload (only a floor with an object over the payload: the assembly hall's motor housing). Quotas (`SHARES`, `WEIGHTS` in `families.py`): feasible 75 %, clarify 15 %, refuse 10 %.

## Split

By task identity `(floor, kind, family, goal)` (atoms in canonical order; the request for a refuse). Each (floor, kind) stratum is cut 40/10/50 in the order of a hash of the identity and the seed, so an identity is in one split only and no identity repeats inside a set.

## How the wording step plugs in

Read a record, keep `goal`/`kind`/`candidates`/`hazards`/`expected` as they are, ask the writer for sentences that say the same request using the `phrases` (and, for a correction, the first and final goal), store them in `text` (per language) and `style`. A written sentence is checked against the label by the same validator and, later, by a reader; the label never comes from the sentence.

## Limits

- The number of distinct requests is finite. `--n` is per floor; when a kind runs out, the floor is scaled down so the shares hold (the small workshop gives about 600 records, its feasible pool is 448 identities; the assembly hall gives 3000). More content in a floor (objects, places, spoken names) raises it.
- The hazard rules are the profile's rules read by regex on object and place names, matched on the true entity, not on the sentence. That they agree with the real robot_agent evaluator was not checked (the evaluator is not importable here and is not edited).
- A profile rule counts only when it is not `enabled: false` and its `enabled_by` layer is not in the profile's `options_off`; a family whose rule is off makes no records (listed in the manifest as `disabled_families`) and a rule id missing from the profile raises ValueError. The shipped profile switches nothing off.
- The oracle models the simulated skills, with the first fault-free outcome; it does not model chance faults, detector misses or the person's answers.
- `ambiguity` uses `none` (feasible), `preference` (clarify), `safety` (refuse); `common_sense` is not produced yet.
- Not covered: locked containers as a labelled refusal, interruptions, conditions, orders of subtasks.
- The wording step and any reader evaluation are not part of this package.
