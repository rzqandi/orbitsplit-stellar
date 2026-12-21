# 🛰️ OrbitSplit — atomic split payouts on Stellar

**Pay a whole team in one Stellar transaction.** One signature, all-or-nothing,
exact to the stroop, no custodian holding the funds in between.

Built for **Stellar Hacks: Full Orbit** (Dec 2026).

## The problem
Splitting a payment on Stellar usually means one transaction per recipient:
N signatures, N fees, and partial-failure states where half the team got paid
and half did not. Spreadsheet splits also lose stroops to rounding.

## How it works
Stellar transactions carry up to **100 operations atomically**. OrbitSplit:
1. Validates every recipient address (full StrKey CRC16 checksum, not just format).
2. Splits the total by weight using largest-remainder rounding — shares always
   sum **exactly** to the total, down to 1 stroop.
3. Emits a deterministic invoice (`invoice_id` = hash of the canonical invoice),
   a SEP-7 `stellar:pay` link per recipient, and the operation plan for one
   atomic transaction. Brand-new wallets are onboarded in the same transaction
   via `create_account` operations; existing wallets get `payment` operations.

## Live testnet proof ✅
One transaction, three recipients, weights 2:1:1, 30 testnet XLM → 15 / 7.5 / 7.5:

- **Tx hash:** `70579b030c9cf420f793fa0e667afe1fbc6950639b2d444ac47955d3132df727`
- **Ledger:** 6369702 · **Operations:** 3 × `create_account` · **Successful:** true
- Verify: https://horizon-testnet.stellar.org/transactions/70579b030c9cf420f793fa0e667afe1fbc6950639b2d444ac47955d3132df727
- Explorer: https://stellar.expert/explorer/testnet/tx/70579b030c9cf420f793fa0e667afe1fbc6950639b2d444ac47955d3132df727
- Full details in [`proof.json`](proof.json). Ephemeral testnet accounts;
  secret keys were never written to disk. No mainnet funds were used.

## How to run
Core + CLI + web UI need **zero dependencies** (Python 3.10+ stdlib only):

```bash
python3 -m orbitsplit demo          # sample 3-way split invoice (JSON)
python3 -m orbitsplit split 100 GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN:2:designer GCEZWKCA5VLDNRLN3RPRJMRZOX3Z6G5CHCGSNFHEYVXM3XOJMDS674JZ:1:developer
python3 -m orbitsplit serve         # web UI at http://127.0.0.1:8765
python3 -m unittest discover -s tests -v   # 12 tests
```

Reproduce the live testnet proof (creates fresh ephemeral accounts):

```bash
pip install stellar-sdk
python3 scripts/testnet_proof.py    # writes a new proof.json
```

## Who it is for
Freelance teams, DAOs, hackathon prize splitters, and small businesses paying
several people from one pot — anyone who wants "everyone gets paid, or nobody
does, and the math is exact" without trusting an intermediary.

## Honest status
Working: split math, checksum validation, SEP-7 links, CLI, web UI, live
testnet atomic payout (above). Not yet: mainnet signing flow in the web UI
(wallet connect), non-XLM assets, and recurring splits. The web UI validates
address format only; full checksum validation runs in the Python core.

## License
MIT — see [LICENSE](LICENSE).
