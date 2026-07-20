from src.bank_registry import DEFAULT_PEER_GROUP, BANK_REGISTRY, get_bank, get_peer_group


def test_default_peer_group_contains_five_banks():
    peers = get_peer_group(DEFAULT_PEER_GROUP)

    assert [bank.ticker for bank in peers] == ["JPM", "BAC", "C", "WFC", "GS"]


def test_registry_ciks_are_sec_padded_strings():
    for bank in BANK_REGISTRY.values():
        assert bank.cik.isdigit()
        assert len(bank.cik) == 10


def test_get_bank_is_case_insensitive():
    assert get_bank("jpm").ticker == "JPM"
