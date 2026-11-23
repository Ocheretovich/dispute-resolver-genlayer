# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from dataclasses import dataclass

from genlayer import *

# Dispute lifecycle (step 1 implements OPEN -> RESPONDED):
#   OPEN -> RESPONDED -> RULED -> APPEALED -> FINAL
STATUS_OPEN = "OPEN"
STATUS_RESPONDED = "RESPONDED"

MAX_TEXT = 1000


@allow_storage
@dataclass
class Dispute:
    claimant: Address
    respondent: Address
    terms: str  # agreed terms of the deal
    claim: str  # claimant's argument and evidence
    defense: str  # respondent's argument and evidence
    status: str


class DisputeResolver(gl.Contract):
    disputes: TreeMap[u256, Dispute]
    next_id: u256

    def __init__(self):
        self.next_id = u256(0)

    # ---------- helpers ----------

    def _check_text(self, name: str, value: str):
        if len(value.strip()) == 0:
            raise Exception(f"{name} must not be empty")
        if len(value) > MAX_TEXT:
            raise Exception(f"{name} is longer than {MAX_TEXT} characters")

    def _get(self, dispute_id: u256) -> Dispute:
        if dispute_id not in self.disputes:
            raise Exception("dispute not found")
        return self.disputes[dispute_id]

    # ---------- write ----------

    @gl.public.write
    def open_dispute(self, respondent: str, terms: str, claim: str):
        sender = gl.message.sender_address
        try:
            respondent_addr = Address(respondent)
        except Exception:
            raise Exception("respondent must be a valid 0x address")
        if respondent_addr == sender:
            raise Exception("respondent must differ from claimant")
        self._check_text("terms", terms)
        self._check_text("claim", claim)

        did = self.next_id
        self.disputes[did] = Dispute(
            claimant=sender,
            respondent=respondent_addr,
            terms=terms,
            claim=claim,
            defense="",
            status=STATUS_OPEN,
        )
        self.next_id = u256(int(did) + 1)

    @gl.public.write
    def respond(self, dispute_id: u256, defense: str):
        d = self._get(dispute_id)
        if gl.message.sender_address != d.respondent:
            raise Exception("only the respondent can respond")
        if d.status != STATUS_OPEN:
            raise Exception("dispute is not open for a response")
        self._check_text("defense", defense)

        d.defense = defense
        d.status = STATUS_RESPONDED

    # ---------- read ----------

    @gl.public.view
    def get_dispute(self, dispute_id: u256) -> dict:
        d = self._get(dispute_id)
        return {
            "claimant": d.claimant.as_hex,
            "respondent": d.respondent.as_hex,
            "terms": d.terms,
            "claim": d.claim,
            "defense": d.defense,
            "status": d.status,
        }

    @gl.public.view
    def total_disputes(self) -> int:
        return int(self.next_id)
