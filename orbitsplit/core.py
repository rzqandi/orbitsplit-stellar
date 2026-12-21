"""OrbitSplit core: zero-dependency split math, StrKey validation, SEP-7 URIs.

Why this exists: paying a team / splitting an invoice on Stellar usually means
one transaction per recipient (N signatures, N fees, partial-failure states
where half the team got paid and half did not). Stellar transactions can carry
up to 100 operations atomically, so a whole split can land -- or fail -- as one.
OrbitSplit computes exact stroop-level shares and emits either (a) one atomic
multi-operation transaction plan, or (b) a SEP-7 `stellar:pay` link per
recipient for wallet-based collection. No custodian ever holds the funds.
"""
from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

STROOPS_PER_XLM = 10_000_000
MAX_OPS_PER_TX = 100  # Stellar protocol limit per transaction
_VERSION_BYTE_ACCOUNT = 6 << 3  # StrKey version byte for G... public keys (48)


# ---------------------------------------------------------------- StrKey ----
def _crc16_xmodem(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def is_valid_stellar_address(address: object) -> bool:
    """True iff `address` is a G... StrKey with a correct CRC16 checksum."""
    if not isinstance(address, str) or len(address) != 56 or not address.startswith("G"):
        return False
    try:
        raw = base64.b32decode(address)
    except Exception:
        return False
    if len(raw) != 35 or raw[0] != _VERSION_BYTE_ACCOUNT:
        return False
    payload, checksum = raw[:-2], raw[-2:]
    return _crc16_xmodem(payload).to_bytes(2, "little") == checksum


# ----------------------------------------------------------------- money ----
def xlm_to_stroops(amount: str) -> int:
    """Parse an XLM decimal string to integer stroops (max 7 dp, > 0)."""
    try:
        value = Decimal(str(amount).strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid amount: {amount!r}") from None
    if value <= 0:
        raise ValueError("amount must be positive")
    stroops = value * STROOPS_PER_XLM
    if stroops != stroops.to_integral_value():
        raise ValueError("amount has more than 7 decimal places (below 1 stroop)")
    return int(stroops)


def stroops_to_xlm(stroops: int) -> str:
    whole, frac = divmod(int(stroops), STROOPS_PER_XLM)
    return f"{whole}.{frac:07d}".rstrip("0").rstrip(".") if frac else str(whole)


@dataclass(frozen=True)
class Recipient:
    address: str
    weight: int = 1
    label: str = ""

    def __post_init__(self):
        if not is_valid_stellar_address(self.address):
            raise ValueError(f"invalid Stellar address: {self.address!r}")
        if not isinstance(self.weight, int) or self.weight <= 0:
            raise ValueError("weight must be a positive integer")


@dataclass(frozen=True)
class Share:
    address: str
    label: str
    weight: int
    stroops: int

    @property
    def xlm(self) -> str:
        return stroops_to_xlm(self.stroops)


def split_amount(total_xlm: str, recipients: list[Recipient]) -> list[Share]:
    """Split `total_xlm` by weight, exact to the stroop (largest remainder).

    Invariant: sum(share.stroops) == xlm_to_stroops(total_xlm), always.
    """
    if not recipients:
        raise ValueError("at least one recipient is required")
    if len(recipients) > MAX_OPS_PER_TX:
        raise ValueError(f"at most {MAX_OPS_PER_TX} recipients fit in one atomic transaction")
    addresses = [r.address for r in recipients]
    if len(set(addresses)) != len(addresses):
        raise ValueError("duplicate recipient address")
    total = xlm_to_stroops(total_xlm)
    if total < len(recipients):
        raise ValueError("total is too small: every share must be at least 1 stroop")
    weight_sum = sum(r.weight for r in recipients)
    floors, remainders = [], []
    for r in recipients:
        exact = total * r.weight
        floors.append(exact // weight_sum)
        remainders.append(exact % weight_sum)
    leftover = total - sum(floors)
    # Largest remainder first; ties broken by input order (deterministic).
    order = sorted(range(len(recipients)), key=lambda i: (-remainders[i], i))
    for i in order[:leftover]:
        floors[i] += 1
    if any(f <= 0 for f in floors):
        raise ValueError("a share rounds to zero; increase the total or rebalance weights")
    return [Share(r.address, r.label, r.weight, floors[i]) for i, r in enumerate(recipients)]


# ------------------------------------------------------------------ SEP-7 ---
def sep7_pay_uri(share: Share, memo: str = "", message: str = "") -> str:
    """SEP-7 `stellar:pay` URI a wallet can open to pay exactly this share."""
    if len(memo.encode()) > 28:
        raise ValueError("memo text exceeds Stellar's 28-byte limit")
    params = [f"destination={share.address}", f"amount={share.xlm}"]
    if memo:
        params += [f"memo={quote(memo, safe='')}", "memo_type=MEMO_TEXT"]
    if message:
        params.append(f"msg={quote(message[:300], safe='')}")
    return "stellar:pay?" + "&".join(params)


# ---------------------------------------------------------------- invoice ---
def build_invoice(total_xlm: str, recipients: list[Recipient], title: str = "",
                  memo: str = "") -> dict:
    """Deterministic invoice: same inputs -> same invoice_id, every time."""
    shares = split_amount(total_xlm, recipients)
    body = {
        "title": title,
        "memo": memo,
        "asset": "XLM",
        "total_xlm": stroops_to_xlm(xlm_to_stroops(total_xlm)),
        "total_stroops": xlm_to_stroops(total_xlm),
        "atomic_operations": len(shares),
        "shares": [
            {"address": s.address, "label": s.label, "weight": s.weight,
             "xlm": s.xlm, "stroops": s.stroops,
             "sep7_uri": sep7_pay_uri(s, memo=memo, message=title)}
            for s in shares
        ],
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    body["invoice_id"] = "orb_" + hashlib.sha256(canonical).hexdigest()[:16]
    return body
