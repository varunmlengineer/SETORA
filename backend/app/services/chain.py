"""Small web3.py adapter for the LoanAuditRegistry contract.

The rest of the backend talks to the chain only through the four methods of
``Web3ChainClient``. Tests swap in an in-memory fake with the same methods.

Two kinds of failure are kept apart because the worker treats them differently:
* ``ChainUnavailable``: the node cannot be reached. Nothing is wrong with the
  event; try again later.
* ``ChainError``: the node answered and the transaction failed or did not
  produce the expected event. Counts as a failed attempt.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings

logger = logging.getLogger("setora.chain")

RECORD_FUNCTIONS = {
    "LoanCreated": "recordLoanCreated",
    "FundingCompleted": "recordFundingCompleted",
    "RepaymentRecorded": "recordRepaymentRecorded",
}


class ChainUnavailable(Exception):
    pass


class ChainError(Exception):
    pass


@dataclass(frozen=True)
class ChainRecord:
    event_name: str
    event_id_hex: str
    loan_ref_hex: str
    record_hash_hex: str
    recorded_at: int
    tx_hash: str
    block_number: int
    contract_address: str


def _b32(hex_value: str) -> bytes:
    raw = bytes.fromhex(hex_value.removeprefix("0x"))
    if len(raw) != 32:
        raise ValueError("expected a 32-byte hex value")
    return raw


def _hex(value) -> str:
    text = value.hex() if hasattr(value, "hex") else str(value)
    return text if text.startswith("0x") else "0x" + text


class Web3ChainClient:
    def __init__(self, rpc_url: str, deployment_file: Path, private_key: str):
        from web3 import Web3

        if not Path(deployment_file).exists():
            raise ChainUnavailable(
                f"contract deployment file not found at {deployment_file}. "
                "Start the Hardhat node and run the deploy script first."
            )
        deployment = json.loads(Path(deployment_file).read_text())
        self._w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 10}))
        self._account = self._w3.eth.account.from_key(private_key)
        self.contract_address: str = Web3.to_checksum_address(deployment["address"])
        self._contract = self._w3.eth.contract(address=self.contract_address, abi=deployment["abi"])
        self._chain_id = deployment.get("chainId")

    # Every call goes through here so that connection problems look the same everywhere.
    def _call(self, action, what: str):
        from requests.exceptions import RequestException
        from web3.exceptions import ContractLogicError, Web3Exception

        try:
            return action()
        except ContractLogicError as exc:
            raise ChainError(f"{what} was rejected by the contract: {exc}") from exc
        except (RequestException, ConnectionError, TimeoutError, OSError) as exc:
            raise ChainUnavailable(f"audit chain not reachable while trying to {what}: {exc}") from exc
        except Web3Exception as exc:
            raise ChainError(f"{what} failed: {exc}") from exc

    def is_available(self) -> bool:
        try:
            return bool(self._call(self._w3.is_connected, "connect"))
        except (ChainUnavailable, ChainError):
            return False

    def is_recorded(self, event_id_hex: str) -> bool:
        return bool(
            self._call(
                lambda: self._contract.functions.isRecorded(_b32(event_id_hex)).call(),
                "check an event id",
            )
        )

    def submit(self, event_type: str, event_id_hex: str, loan_ref_hex: str, record_hash_hex: str) -> str:
        function = getattr(self._contract.functions, RECORD_FUNCTIONS[event_type])(
            _b32(event_id_hex), _b32(loan_ref_hex), _b32(record_hash_hex)
        )

        def send() -> str:
            tx = function.build_transaction(
                {
                    "from": self._account.address,
                    "nonce": self._w3.eth.get_transaction_count(self._account.address, "pending"),
                    "chainId": self._chain_id or self._w3.eth.chain_id,
                }
            )
            signed = self._account.sign_transaction(tx)
            return _hex(self._w3.eth.send_raw_transaction(signed.raw_transaction))

        return self._call(send, f"submit {event_type}")

    def _record_from_log(self, event_name: str, log) -> ChainRecord:
        args = log["args"]
        return ChainRecord(
            event_name=event_name,
            event_id_hex=_hex(args["eventId"]),
            loan_ref_hex=_hex(args["loanRef"]),
            record_hash_hex=_hex(args["recordHash"]),
            recorded_at=int(args["recordedAt"]),
            tx_hash=_hex(log["transactionHash"]),
            block_number=int(log["blockNumber"]),
            contract_address=self.contract_address,
        )

    def wait_for_record(self, event_type: str, tx_hash: str, timeout: float) -> ChainRecord | None:
        """Return the event emitted by ``tx_hash``; None if it is not mined yet."""
        from web3.exceptions import TimeExhausted, TransactionNotFound
        from web3.logs import DISCARD

        def fetch():
            try:
                return self._w3.eth.wait_for_transaction_receipt(
                    tx_hash, timeout=timeout, poll_latency=0.25
                )
            except (TimeExhausted, TransactionNotFound):
                return None

        receipt = self._call(fetch, "read a transaction receipt")
        if receipt is None:
            return None
        if receipt["status"] != 1:
            raise ChainError(f"transaction {tx_hash} was mined but reverted")
        logs = getattr(self._contract.events, event_type)().process_receipt(receipt, errors=DISCARD)
        ours = [log for log in logs if log["address"] == self.contract_address]
        if not ours:
            raise ChainError(f"transaction {tx_hash} did not emit a {event_type} event")
        return self._record_from_log(event_type, ours[0])

    def find_record(self, event_type: str, event_id_hex: str) -> ChainRecord | None:
        """Look an event up on-chain by its (indexed) event id."""

        def fetch():
            return getattr(self._contract.events, event_type)().get_logs(
                from_block=0, argument_filters={"eventId": _b32(event_id_hex)}
            )

        logs = self._call(fetch, "search the audit contract")
        return self._record_from_log(event_type, logs[0]) if logs else None


def build_chain_client(settings: Settings) -> Web3ChainClient | None:
    """Create the chain client, or return None when the audit chain is not set up.

    With no client the outbox simply keeps its events PENDING. Nothing is ever
    marked confirmed without a real receipt.
    """
    if not settings.chain_enabled:
        logger.info("Audit chain disabled by configuration; audit events will stay PENDING.")
        return None
    if not settings.chain_writer_private_key:
        logger.warning("CHAIN_WRITER_PRIVATE_KEY is not set; audit events will stay PENDING.")
        return None
    try:
        return Web3ChainClient(
            settings.chain_rpc_url, settings.chain_deployment_file, settings.chain_writer_private_key
        )
    except ChainUnavailable as exc:
        logger.warning("%s Audit events will stay PENDING.", exc)
        return None
