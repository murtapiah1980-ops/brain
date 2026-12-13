"""The verbs of hands/chart (docs/hands.md, "chart").

  R  read [--coin COIN] [--days N]
       fetch the candles, draw the PNG, answer the numbers a post may quote.
       A post attaches the PNG at `path` and quotes only the numbers here:
       last_close, change_pct, high, low. No key, no wallet, no trade.

Defaults: the solana token Teeny holds (CoinGecko id tiny-humans-ai; the bare id "tiny" is a different asset), over the last 7 days.
"""

from __future__ import annotations

import argparse
from typing import Any

from .. import hand
from . import candles, render


# I refuse a coin name over 100 characters: it becomes my chart
# filename, and a longer name would crash on the filesystem limit
# instead of failing here as a clean usage error.
def _coin(value: str) -> str:
    if not value or len(value) > 100 or not all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in value):
        raise argparse.ArgumentTypeError(
            "--coin is a bare name of at most 100 characters: "
            "ASCII letters, digits, - and _"
        )
    return value
  
  
DAYS = (1, 7, 14, 30, 90, 180, 365)


def _days(value: str) -> int:
    if not (value.isascii() and value.isdigit()):
        raise argparse.ArgumentTypeError(f"--days is one of {', '.join(map(str, DAYS))}")
    # Refuse an over-long digit string here, before int(): past Python's
    # digit limit int() raises ValueError, which argparse turns into a
    # usage error echoing the whole value to stderr. The same refusal as
    # every other bad --days keeps that output to the one-line message.
    digits = value.lstrip("0") or "0"
    if len(digits) > len(str(max(DAYS))):
        raise argparse.ArgumentTypeError(f"--days is one of {', '.join(map(str, DAYS))}")
    number = int(digits)
    if number not in DAYS:
        raise argparse.ArgumentTypeError(f"--days is one of {', '.join(map(str, DAYS))}")
    return number


def _read(args: argparse.Namespace, _body: Any) -> dict[str, Any]:
    fetched = candles.fetch(args.coin, args.days)
    out = render.render(candles.rows(args.coin, args.days), render.path_for(args.coin, args.days))
    return {**out, "coin": fetched["coin"], "days": fetched["days"]}


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="hands/chart", description="The candles of the token Teeny holds, drawn.")
    verbs = root.add_subparsers(dest="verb")

    def verb(name: str, handler: Any, help: str) -> argparse.ArgumentParser:
        sub = verbs.add_parser(name, help=help)
        sub.set_defaults(handler=handler, takes_body=False)
        return sub

    read = verb("read", _read, "fetch, render, and answer the numbers a post may quote")
    read.add_argument("--coin", type=_coin, default="tiny-humans-ai")
    read.add_argument("--days", type=_days, default=7)
    return root


def main(argv: list[str]) -> int:
    return hand.run("chart", parser(), argv)
