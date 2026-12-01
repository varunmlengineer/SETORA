"""An in-memory stand-in for the audit contract, with the same four methods as Web3ChainClient.

It mimics the contract's behaviour that matters to the worker: duplicate event
ids are rejected, a transaction can be pending before it is mined, and the node
can be down.
"""
from __future__ import annotations

from app.services.chain import ChainError, ChainRecord, ChainUnavailable


class FakeChain:
    contract_address = "0x5FbDB2315678afecb367f032d93F642f64180aa3"

    def __init__(self):
        self.records: dict[str, ChainRecord] = {}     # event id -> record
        self.by_tx: dict[str, ChainRecord] = {}
        self.submissions = 0
        self.block = 0
        self.down = False            # node unreachable
        self.reject = False          # contract reverts every submission
        self.hold_mining = False     # transactions are accepted but not mined yet
        self._held: dict[str, ChainRecord] = {}

    def _check_up(self):
        if self.down:
            raise ChainUnavailable("audit chain not reachable (fake)")

    def is_available(self) -> bool:
        return not self.down

    def is_recorded(self, event_id_hex: str) -> bool:
        self._check_up()
        return event_id_hex in self.records

    def submit(self, event_type, event_id_hex, loan_ref_hex, record_hash_hex) -> str:
        self._check_up()
        if self.reject:
            raise ChainError("execution reverted (fake)")
        if event_id_hex in self.records:
            raise ChainError("DuplicateEvent")
        self.submissions += 1
        tx_hash = "0x" + f"{self.submissions:064x}"
        record = ChainRecord(event_type, event_id_hex, loan_ref_hex, record_hash_hex,
                             1_700_000_000 + self.submissions, tx_hash, 0, self.contract_address)
        if self.hold_mining:
            self._held[tx_hash] = record
        else:
            self._mine(record)
        return tx_hash

    def _mine(self, record: ChainRecord) -> None:
        self.block += 1
        mined = ChainRecord(**{**record.__dict__, "block_number": self.block})
        self.records[mined.event_id_hex] = mined
        self.by_tx[mined.tx_hash] = mined

    def mine_held(self) -> None:
        for record in self._held.values():
            self._mine(record)
        self._held.clear()

    def wait_for_record(self, event_type, tx_hash, timeout):
        self._check_up()
        return self.by_tx.get(tx_hash)

    def find_record(self, event_type, event_id_hex):
        self._check_up()
        return self.records.get(event_id_hex)
