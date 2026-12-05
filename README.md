# DisputeResolver — GenLayer Intelligent Contract

A reusable two-party dispute primitive. A claimant opens a dispute against a
respondent over agreed terms, the respondent answers, and GenLayer validators
rule independently on the terms and the evidence. The losing party (or either
party, if the evidence was insufficient) may appeal once, **inside a bounded
appeal window**, with **new evidence**, which triggers a fresh consensus ruling.
If nobody appeals, **anyone can finalize** the first ruling once the window has
passed, so a losing party cannot block a binding outcome by doing nothing.

Deployed on GenLayer Studionet: `<CONTRACT_ADDRESS>`

## Why consensus is needed

Whether a deliverable met the agreed terms is a judgement over unstructured
text, not something code can check. Each ruling goes through
`gl.eq_principle.prompt_non_comparative`: the leader proposes a verdict and every
validator independently assesses it against explicit criteria. The criteria bind
the verdict to the submitted terms and arguments (a different *outcome* is not
equivalent; different *wording* is), so validators cannot simply echo the leader.

## Lifecycle

```
OPEN --respond--> RESPONDED --rule--> RULED --+-- appeal (inside window) --> APPEALED --rule_appeal--> FINAL
                                              |
                                              +-- finalize (after window, no appeal) ----------------> FINAL
```

The appeal window (seconds) is a constructor argument, bounded between 1 second
and 30 days. It starts when the first ruling is stored and is measured with the
transaction datetime, which is identical for every validator.

| Transition | Who may call it | Rules |
|---|---|---|
| `open_dispute` | anyone (becomes claimant) | respondent must be a valid `0x` address and differ from the claimant; texts non-empty, max 1000 chars |
| `respond` | the respondent only | dispute must be `OPEN`; one response |
| `rule` | anyone (liveness) | dispute must be `RESPONDED` |
| `appeal` | a party to the dispute | dispute must be `RULED` and the window still open; the winning party cannot appeal; if the verdict was `INSUFFICIENT` either party may; requires new evidence; one appeal only |
| `rule_appeal` | anyone | dispute must be `APPEALED`; ruling considers the original arguments plus the appeal evidence |
| `finalize` | anyone | dispute must be `RULED` and the appeal window must have passed; no cooperation from either party is needed |

Verdicts: `CLAIMANT`, `RESPONDENT`, `INSUFFICIENT`.
The final `outcome` is `UNAPPEALED` (finalized without appeal), or `UPHELD` /
`OVERTURNED` after an appeal (`first_verdict` keeps the original ruling).

## Composability

`get_outcome(dispute_id)` returns `{final, verdict, winner, outcome}`. Only a
`FINAL` dispute is binding (`final: true`), and every ruled dispute reaches
`FINAL` either through `finalize` or `rule_appeal`, so another contract (for
example an escrow) can always obtain a binding `winner` without re-implementing
the dispute logic.

## Design notes

- **No silent fallbacks.** Invalid JSON, an unknown verdict or an empty
  reasoning from the model reverts the transaction; the dispute stays in its
  previous state.
- **Prompt-injection resistance.** Party texts are passed as clearly delimited
  untrusted data, and both the prompt and the validator criteria forbid obeying
  instructions embedded in them.
- **Role-based access** is enforced on the sender address at every transition.

## Methods

Constructor: `appeal_window_seconds` (1 .. 2,592,000).
Write: `open_dispute(respondent, terms, claim)`, `respond(dispute_id, defense)`,
`rule(dispute_id)`, `appeal(dispute_id, evidence)`, `rule_appeal(dispute_id)`,
`finalize(dispute_id)`.
Read: `get_dispute(dispute_id)`, `get_outcome(dispute_id)`,
`get_appeal_window()`, `total_disputes()`.

## Manual test scenarios (GenLayer Studio, two accounts)

Deploy with a short window for testing, e.g. `appeal_window_seconds = 120`.
Account A is the claimant, account B the respondent.

**Setup (both paths).** A: `open_dispute(<B's address>, "Designer delivers a logo within 3 days of payment", "It is day 10 and I received nothing")`.
B: `respond(0, "I emailed the logo files on day 2")`. Any account: `rule(0)`
-> status `RULED`, `appeal_deadline` is set. In our run the validators returned
`INSUFFICIENT`, noting there was no sent-mail record and no proof of the
payment date.

**Path 1: finalization without appeal.**
1. Any account: `finalize(0)` immediately -> reverts ("appeal window is still open").
2. Wait for the window to pass, then any account: `finalize(0)` -> status `FINAL`, `outcome = UNAPPEALED`.
3. `get_outcome(0)` -> `final: true` with the verdict and winner (empty winner for `INSUFFICIENT`).

**Path 2: appeal.** Repeat the setup as dispute `1`, then
1. Either party (verdict `INSUFFICIENT`): `appeal(1, "Sent-mail log shows the email with logo.zip delivered on day 2; payment was received on day 1")` inside the window.
2. Any account: `rule_appeal(1)` -> status `FINAL`, `outcome` is `UPHELD` or `OVERTURNED`.
3. `get_outcome(1)` -> `final: true`.

Access-control checks (each must revert): self-dispute, `respond` from a
non-respondent, a second `respond`, a second `rule`, `appeal` from a third
party, `appeal` by the winning party, `appeal` after the window has closed,
`finalize` while the window is open, `finalize` on an appealed dispute.

## Known limitations

- The stored reasoning is capped at 500 characters and may end mid-sentence.
- One appeal per dispute; there is no escrow logic inside this contract (it is
  meant to be composed with one).
- A respondent who never answers leaves a dispute in `OPEN`; a default-judgment
  rule for missing responses is not implemented.
- Verified on GenLayer Studio only.
