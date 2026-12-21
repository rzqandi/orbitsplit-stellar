# AGENTS.md — run instructions for judges
- Demo (no dependencies): `python3 -m orbitsplit demo`
- Web UI: `python3 -m orbitsplit serve` → http://127.0.0.1:8765
- Tests: `python3 -m unittest discover -s tests -v` (12 tests, stdlib only)
- Live testnet proof already on-chain: see proof.json / README (tx 70579b03…df727).
  Reproduce with `pip install stellar-sdk && python3 scripts/testnet_proof.py`.
- No environment variables, no secrets. Testnet only; no mainnet funds.
