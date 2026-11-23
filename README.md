# DisputeResolver — GenLayer Intelligent Contract

A reusable two-party dispute primitive. A claimant opens a dispute against a
respondent over agreed terms, the respondent answers, and GenLayer validators
rule independently on the terms and the evidence. The losing party (or either
party, if the evidence was insufficient) may appeal once with **new evidence**,
which triggers a fresh consensus ruling and a final outcome that other contracts
can consume.

Deployed on GenLayer Studionet: `0x412764A41EED74ec49E9C4abCE765eF93dCC15ef`

## Why consensus is needed

Whether a deliverable met the agreed terms is a judgement over unstructured
text, not something code can check. Each ruling goes through
`gl.eq_principle.prompt_non_comparative`: the leader proposes a verdict and every
validator independently assesses it against explicit criteria. The criteria bind
the verdict to the submitted terms and arguments (a different *outcome* is not
equivalent; different *wording* is), so validators cannot simply echo the leader.

## Lifecycle

```
OPEN --respond--> RESPONDED --rule--> RULED --appeal--> APPEALED --rule_appeal--> FINAL
```

| Transition | Who may call it | Rules |
|---|---|---|
| `open_dispute` | anyone (becomes claimant) | respondent must be a valid `0x` address and differ from the claimant; texts non-empty, max 1000 chars |
| `respond` | the respondent only | dispute must be `OPEN`; one response |
| `rule` | anyone (liveness) | dispute must be `RESPONDED` |
| `appeal` | a party to the dispute | dispute must be `RULED`; the winning party cannot appeal; if the verdict was `INSUFFICIENT` either party may; requires new evidence; one appeal only |
| `rule_appeal` | anyone | dispute must be `APPEALED`; ruling considers the original arguments plus the appeal evidence |

Verdicts: `CLAIMANT`, `RESPONDENT`, `INSUFFICIENT`.
After an appeal the dispute stores `first_verdict` and an `outcome` of
`UPHELD` or `OVERTURNED`.

## Composability

`get_outcome(dispute_id)` returns `{final, verdict, winner}`. Only a `FINAL`
dispute is binding (`final: true`), so another contract (for example an escrow)
can release funds to `winner` without re-implementing the dispute logic.

## Design notes

- **No silent fallbacks.** Invalid JSON, an unknown verdict or an empty
  reasoning from the model reverts the transaction; the dispute stays in its
  previous state.
- **Prompt-injection resistance.** Party texts are passed as clearly delimited
  untrusted data, and both the prompt and the validator criteria forbid obeying
  instructions embedded in them.
- **Role-based access** is enforced on the sender address at every transition.

## Methods

Write: `open_dispute(respondent, terms, claim)`, `respond(dispute_id, defense)`,
`rule(dispute_id)`, `appeal(dispute_id, evidence)`, `rule_appeal(dispute_id)`.
Read: `get_dispute(dispute_id)`, `get_outcome(dispute_id)`, `total_disputes()`.

## Manual test scenario (GenLayer Studio, two accounts)

1. Account A: `open_dispute(<B's address>, "Designer delivers a logo within 3 days of payment", "It is day 10 and I received nothing")`.
2. Account B: `respond(0, "I emailed the logo files on day 2")`.
3. Any account: `rule(0)` -> status `RULED`. In our run the validators returned
   `INSUFFICIENT`, noting that there was no sent-mail record and no proof of the
   payment date.
4. Account B: `appeal(0, "Sent-mail log shows the email with logo.zip delivered on day 2; payment was received on day 1")`.
5. Any account: `rule_appeal(0)` -> status `FINAL`, `outcome` is `UPHELD` or `OVERTURNED`.
6. `get_outcome(0)` -> `final: true` with the winner's address (empty for `INSUFFICIENT`).

Access-control checks (each must revert): self-dispute, `respond` from a
non-respondent, a second `respond`, a second `rule`, `appeal` from a third
party, `appeal` by the winning party.

## Known limitations

- The stored reasoning is capped at 500 characters and may end mid-sentence.
- One appeal per dispute; there is no deadline or escrow logic inside this
  contract (it is meant to be composed with one).
- Verified on GenLayer Studio only.
