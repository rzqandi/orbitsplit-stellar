"""Live Stellar TESTNET proof: one atomic transaction, three split payments.

Creates ephemeral testnet-only accounts (friendbot-funded, no real funds, no
secrets persisted), computes shares with OrbitSplit core, submits ONE
transaction carrying three create_account operations (new-wallet onboarding + payout in one), and writes proof.json with the
public keys + transaction hash so judges can verify on Horizon / Stellar Expert.

Run:  pip install stellar-sdk && python3 scripts/testnet_proof.py
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from orbitsplit import Recipient, build_invoice  # noqa: E402
from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder  # noqa: E402

HORIZON = "https://horizon-testnet.stellar.org"
TOTAL_XLM = "30"  # testnet XLM, weights 2:1:1 -> 15 / 7.5 / 7.5


def friendbot(public_key: str) -> None:
    for attempt in range(8):
        try:
            req = urllib.request.Request(f"https://friendbot.stellar.org/?addr={public_key}",
                                         headers={"User-Agent": "orbitsplit-testnet-proof/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                assert r.status == 200, r.status
            return
        except Exception:
            if attempt == 7:
                raise
            time.sleep(3 * (attempt + 1))


def main() -> int:
    sender = Keypair.random()
    people = [(Keypair.random(), 2, "designer"), (Keypair.random(), 1, "developer"),
              (Keypair.random(), 1, "writer")]
    print("funding ephemeral testnet accounts via friendbot ...")
    friendbot(sender.public_key); time.sleep(2)
    # Recipients are brand-new wallets: the atomic tx itself creates them
    # (create_account ops), so only the sender needs friendbot funding.

    invoice = build_invoice(TOTAL_XLM,
                            [Recipient(kp.public_key, w, label) for kp, w, label in people],
                            "OrbitSplit testnet proof", "orbitsplit")
    print(json.dumps(invoice, indent=2))

    server = Server(HORIZON)
    account = server.load_account(sender.public_key)
    builder = TransactionBuilder(account, Network.TESTNET_NETWORK_PASSPHRASE, base_fee=100)
    for share in invoice["shares"]:  # N payment ops, ONE atomic transaction
        builder.append_create_account_op(share["address"], share["xlm"])
    tx = builder.add_text_memo("orbitsplit").set_timeout(60).build()
    tx.sign(sender)
    tx_hash = tx.hash_hex()
    print("submitting atomic tx", tx_hash)
    try:
        result = server.submit_transaction(tx)
    except Exception as exc:  # timeout != failure: poll by hash before giving up
        print("submit unclear:", exc, "- polling by hash")
        result = None
        for _ in range(12):
            time.sleep(5)
            try:
                req = urllib.request.Request(f"{HORIZON}/transactions/{tx_hash}",
                                             headers={"User-Agent": "orbitsplit-testnet-proof/1.0"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    result = json.load(r)
                break
            except Exception:
                continue
        if result is None:
            raise SystemExit(f"tx {tx_hash} not confirmed on testnet; rerun the script")
    proof = {
        "network": "stellar-testnet",
        "invoice_id": invoice["invoice_id"],
        "sender": sender.public_key,
        "shares": invoice["shares"],
        "transaction_hash": result["hash"],
        "ledger": result["ledger"],
        "operations_in_one_atomic_tx": len(invoice["shares"]),
        "verify": f"{HORIZON}/transactions/{result['hash']}",
        "explorer": f"https://stellar.expert/explorer/testnet/tx/{result['hash']}",
        "note": "Ephemeral testnet accounts; secret keys were never written to disk.",
    }
    out = os.path.join(os.path.dirname(__file__), "..", "proof.json")
    with open(out, "w") as fh:
        json.dump(proof, fh, indent=2)
    print("PROOF OK", proof["transaction_hash"], "ledger", proof["ledger"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
