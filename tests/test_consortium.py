from __future__ import annotations

from src.consortium import ConsortiumVault
from src.meko_client import MekoClient


def test_consortium_hmac_no_pii_and_cross_bank_intercept() -> None:
    meko = MekoClient("dp_live", "dp_pat", mock=True)
    vault = ConsortiumVault(meko)

    pub = vault.publish_confirmed_mule(
        source_bank="BANK-A",
        beneficiary_id="MULE-SECRET-IBAN-99",
        device_hash="dev_burner_xyz",
        ttp_label="app_bank_impersonation_scam",
        event_ts="2026-11-03T12:00:00Z",
    )
    assert pub["published"] is True
    assert pub["pii_scrubbed"] is True
    assert "MULE-SECRET-IBAN-99" not in str(pub)
    assert "dev_burner_xyz" not in str(pub)

    # Confirm persisted memory in consortium namespace contains zero raw PII
    stored = meko._memories[meko.consortium_datapack_id]
    assert len(stored) == 1
    assert "MULE-SECRET-IBAN-99" not in stored[0].text
    assert stored[0].metadata["pii_scrubbed"] is True

    # Bank B queries the same mule destination and intercepts instantaneously
    hit = vault.lookup_ioc(beneficiary_id="MULE-SECRET-IBAN-99", querying_bank="BANK-B")
    assert hit["hit"] is True
    assert hit["cross_bank_relay"] is True
    assert hit["pii_exposed"] is False
    assert hit["source_banks"] == ["BANK-A"]
