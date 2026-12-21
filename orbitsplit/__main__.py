"""CLI:  python3 -m orbitsplit demo | split | serve"""
import argparse
import functools
import http.server
import json
import os
import sys

from .core import Recipient, build_invoice

# Well-known Stellar testnet-style demo addresses are generated in tests/proof;
# the demo below uses two valid public keys from the Stellar docs examples.
DEMO = [
    Recipient("GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN", 2, "designer"),
    Recipient("GCEZWKCA5VLDNRLN3RPRJMRZOX3Z6G5CHCGSNFHEYVXM3XOJMDS674JZ", 1, "developer"),
    Recipient("GANGVE4FKZC3QWKQZ2SDNCVVKW323ZWEPCDZN32MQRTQW3ZHWCO5MQEH", 1, "writer"),
]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="orbitsplit", description="Atomic Stellar split payouts")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="print a sample 3-way split invoice as JSON")
    s = sub.add_parser("split", help="split TOTAL among ADDR[:WEIGHT[:LABEL]] ...")
    s.add_argument("total")
    s.add_argument("recipients", nargs="+")
    s.add_argument("--title", default="")
    s.add_argument("--memo", default="")
    v = sub.add_parser("serve", help="serve the static web UI")
    v.add_argument("--port", type=int, default=8765)
    args = p.parse_args(argv)

    try:
        if args.cmd == "demo":
            print(json.dumps(build_invoice("100", DEMO, "Demo team payout", "orbitsplit-demo"), indent=2))
        elif args.cmd == "split":
            recips = []
            for spec in args.recipients:
                parts = spec.split(":")
                recips.append(Recipient(parts[0],
                                        int(parts[1]) if len(parts) > 1 else 1,
                                        parts[2] if len(parts) > 2 else ""))
            print(json.dumps(build_invoice(args.total, recips, args.title, args.memo), indent=2))
        elif args.cmd == "serve":
            web = os.path.join(os.path.dirname(__file__), "..", "web")
            handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=web)
            print(f"OrbitSplit UI at http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
            http.server.HTTPServer(("127.0.0.1", args.port), handler).serve_forever()
    except (ValueError, IndexError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
