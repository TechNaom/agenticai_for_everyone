"""Configurable bank universe for peer-review workflows."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Bank:
    ticker: str
    cik: str
    name: str
    country: str = "US"
    peer_groups: tuple[str, ...] = ()


DEFAULT_PEER_GROUP = "default_us_major_banks"


BANK_REGISTRY: dict[str, Bank] = {
    "JPM": Bank(
        ticker="JPM",
        cik="0000019617",
        name="JPMorgan Chase",
        peer_groups=(DEFAULT_PEER_GROUP,),
    ),
    "BAC": Bank(
        ticker="BAC",
        cik="0000070858",
        name="Bank of America",
        peer_groups=(DEFAULT_PEER_GROUP,),
    ),
    "C": Bank(
        ticker="C",
        cik="0000831001",
        name="Citigroup",
        peer_groups=(DEFAULT_PEER_GROUP,),
    ),
    "WFC": Bank(
        ticker="WFC",
        cik="0000072971",
        name="Wells Fargo",
        peer_groups=(DEFAULT_PEER_GROUP,),
    ),
    "GS": Bank(
        ticker="GS",
        cik="0000886982",
        name="Goldman Sachs",
        peer_groups=(DEFAULT_PEER_GROUP,),
    ),
    "MS": Bank(
        ticker="MS",
        cik="0000895421",
        name="Morgan Stanley",
        peer_groups=("additional_us_peer",),
    ),
}


CIK_BY_TICKER: dict[str, str] = {
    ticker: bank.cik for ticker, bank in BANK_REGISTRY.items()
}


def get_bank(ticker: str) -> Bank:
    """Return a bank by ticker, case-insensitively."""
    normalized = ticker.upper()
    try:
        return BANK_REGISTRY[normalized]
    except KeyError as exc:
        known = ", ".join(sorted(BANK_REGISTRY))
        raise ValueError(f"Unknown ticker '{ticker}'. Known tickers: {known}") from exc


def get_peer_group(group: str = DEFAULT_PEER_GROUP) -> list[Bank]:
    """Return banks tagged for a configurable peer group."""
    return [
        bank
        for bank in BANK_REGISTRY.values()
        if group in bank.peer_groups
    ]
