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


def test_commutative_dh_psi_independent_keys_and_dp_telemetry() -> None:
    from src.consortium import DHPSIParty, dh_psi_check_intersection

    bank_a = DHPSIParty("BANK-A", private_exponent=1234567890123456789)
    bank_b = DHPSIParty("BANK-B", private_exponent=9876543210987654321)

    res = dh_psi_check_intersection(
        bank_a_party=bank_a,
        bank_b_party=bank_b,
        bank_a_iocs=[("beneficiary", "MULE-SECRET-01"), ("device", "dev_ring_42")],
        bank_b_queries=[("beneficiary", "CLEAN-VENDOR-99"), ("beneficiary", "MULE-SECRET-01")],
    )
    assert res["protocol"] == "DH-PSI-RFC3526-MODP-2048"
    assert res["shared_pepper_used"] is False
    assert res["plaintext_pii_exposed"] is False
    assert res["intersection_count"] == 1
    assert res["matched_query_indices"] == [1]

    meko = MekoClient("dp_live", "dp_pat", mock=True)
    vault = ConsortiumVault(meko)
    vault.publish_confirmed_mule("BANK-A", beneficiary_id="MULE-DP-1", event_ts="2026-11-03T12:00:00Z")
    dp = vault.get_dp_telemetry(epsilon=1.0, seed=42)
    assert dp["exact_counts_exposed"] is False
    assert dp["epsilon"] == 1.0
    assert dp["noisy_published_count"] >= 0.0
