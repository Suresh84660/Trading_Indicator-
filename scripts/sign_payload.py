"""Utility to compute HMAC-SHA256 signature for a payload file using a secret.

Usage:
  python scripts/sign_payload.py examples/alert_example.json --secret change_this

This will print a hex signature that you can use with the webhook server as X-Signature or ?sig=
"""
import argparse
import json
import hmac
import hashlib


def compute_sig(secret: str, payload_bytes: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("payload", help="Path to payload JSON file")
    parser.add_argument("--secret", required=True, help="Shared secret to compute HMAC with")
    args = parser.parse_args(argv)

    raw = open(args.payload, "rb").read()
    sig = compute_sig(args.secret, raw)
    print(sig)


if __name__ == "__main__":
    main()
