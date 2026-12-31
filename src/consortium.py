"""
Pseudonymised Multi-Bank Consortium Sharing Vault (`fraud-consortium-shared`).

Publishes shared-pepper HMAC-SHA256 pseudonymised tokens (`hmac_iban_*`, `hmac_dev_*`)
and PII-scrubbed TTP summaries to the governed consortium tier so Bank B can intercept
cross-bank mule cash-outs in <1ms locally without exchanging plaintext PII.
Note: under GDPR, keyed HMAC tokens remain pseudonymised personal data; production
multi-bank deployments require bilateral PSI/MPC or HSM-enclaved key agreements.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import warnings
from typing import Any

from .meko_client import MekoClient

CONSORTIUM_NAMESPACE = "fraud-consortium-shared"
_DEFAULT_CONSORTIUM_PEPPER = "mekosun-consortium-pepper-v2"


def _consortium_pepper() -> str:
    return os.getenv("MEKO_CONSORTIUM_PEPPER", _DEFAULT_CONSORTIUM_PEPPER)


def is_using_default_pepper() -> bool:
    return not os.getenv("MEKO_CONSORTIUM_PEPPER") or os.getenv("MEKO_CONSORTIUM_PEPPER") == _DEFAULT_CONSORTIUM_PEPPER


class ConsortiumVault:
    """PII-free cross-bank HMAC IOC publisher and sub-millisecond hot lookup index."""

    def __init__(self, meko: MekoClient, pepper: str | None = None) -> None:
        self.meko = meko
        self._pepper = (pepper or _consortium_pepper()).encode("utf-8")
        # token -> list of scrubbed consortium records (no raw PII)
        self._token_index: dict[str, list[dict[str, Any]]] = {}
        self.published_count: int = 0
        self.intercept_count: int = 0

    def tokenize_entity(self, kind: str, raw_value: str) -> str:
        """Compute deterministic privacy-preserving HMAC token for an IBAN/beneficiary/device."""
        cleaned = (raw_value or "").strip()
        if not cleaned:
            return ""
        digest = hmac.new(self._pepper, f"{kind}:{cleaned}".encode("utf-8"), hashlib.sha256).hexdigest()[:16]
        prefix = "hmac_iban" if kind == "beneficiary" else "hmac_dev"
        return f"{prefix}_{digest}"

    def publish_confirmed_mule(
        self,
        source_bank: str,
        beneficiary_id: str | None = None,
        device_hash: str | None = None,
        ttp_label: str = "confirmed_mule_cashout",
        event_ts: str = "",
    ) -> dict[str, Any]:
        """Strip all raw PII and publish HMAC-tokenized mule IOCs to `fraud-consortium-shared`."""
        iban_tok = self.tokenize_entity("beneficiary", beneficiary_id) if beneficiary_id else ""
        dev_tok = self.tokenize_entity("device", device_hash) if device_hash else ""
        if not iban_tok and not dev_tok:
            return {"published": False, "reason": "no_entity_ioc"}

        tokens = [t for t in (iban_tok, dev_tok) if t]
        # Avoid duplicate identical token publications from same source bank
        existing_for_first = self._token_index.get(tokens[0], [])
        if any(r["source_bank"] == source_bank and r["ttp_label"] == ttp_label for r in existing_for_first):
            return {
                "published": False,
                "already_shared": True,
                "iban_hmac": iban_tok or None,
                "device_fp_hmac": dev_tok or None,
            }

        scrubbed_rec = {
            "namespace": CONSORTIUM_NAMESPACE,
            "source_bank": source_bank,
            "iban_hmac": iban_tok or None,
            "device_fp_hmac": dev_tok or None,
            "ttp_label": ttp_label,
            "published_at": event_ts,
            "pii_scrubbed": True,
        }
        for tok in tokens:
            self._token_index.setdefault(tok, []).append(scrubbed_rec)

        summary_text = (
            f"Consortium IOC [{CONSORTIUM_NAMESPACE}] source={source_bank} "
            f"ttp={ttp_label} tokens={' '.join(tokens)} (PII scrubbed)"
        )
        target_dp = getattr(self.meko, "consortium_datapack_id", self.meko.patterns_datapack_id)
        mem_res = self.meko.memory_add(
            datapack_id=target_dp,
            agent_id="consortium-relay",
            text=summary_text,
            metadata=scrubbed_rec,
        )
        self.published_count += 1
        return {
            "published": True,
            "memory_id": mem_res.get("memory_id", ""),
            **scrubbed_rec,
        }

    def lookup_ioc(
        self,
        beneficiary_id: str | None = None,
        device_hash: str | None = None,
        querying_bank: str = "BANK-B",
    ) -> dict[str, Any]:
        """O(1) hot lookup of counterparty beneficiary/device HMAC against consortium vault."""
        matched_tokens: list[str] = []
        source_banks: set[str] = set()
        ttp_labels: set[str] = set()

        for kind, raw in (("beneficiary", beneficiary_id), ("device", device_hash)):
            if not raw:
                continue
            tok = self.tokenize_entity(kind, raw)
            hits = self._token_index.get(tok, [])
            if hits:
                matched_tokens.append(tok)
                for h in hits:
                    source_banks.add(str(h["source_bank"]))
                    ttp_labels.add(str(h["ttp_label"]))

        hit = bool(matched_tokens)
        cross_bank = hit and any(b != querying_bank for b in source_banks)
        if cross_bank:
            self.intercept_count += 1

        return {
            "hit": hit,
            "cross_bank_relay": cross_bank,
            "querying_bank": querying_bank,
            "matched_tokens": matched_tokens,
            "source_banks": sorted(source_banks),
            "ttp_labels": sorted(ttp_labels),
            "pii_exposed": False,
        }

    def get_dp_telemetry(self, epsilon: float = 1.0, seed: int | None = None) -> dict[str, Any]:
        """Return epsilon-differential-privacy Laplace-noised consortium counts."""
        import math
        import random

        eps = max(0.05, float(epsilon))
        scale = 1.0 / eps
        rng = random.Random(seed)

        def _laplace() -> float:
            u = rng.random() - 0.5
            return -scale * (1.0 if u >= 0 else -1.0) * math.log(max(1e-12, 1.0 - 2.0 * abs(u)))

        noisy_pub = max(0.0, self.published_count + _laplace())
        noisy_int = max(0.0, self.intercept_count + _laplace())
        return {
            "epsilon": round(eps, 3),
            "mechanism": "Laplace(0, 1/epsilon)",
            "noisy_published_count": round(noisy_pub, 2),
            "noisy_intercept_count": round(noisy_int, 2),
            "exact_counts_exposed": False,
        }


# ---------------------------------------------------------------------------
# Commutative Diffie-Hellman PSI over RFC 3526 2048-bit MODP Group 14
# ---------------------------------------------------------------------------

# RFC 3526 Section 3: 2048-bit MODP safe prime p = 2q + 1
_RFC3526_MODP_2048_P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD1"
    "29024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245"
    "E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3D"
    "C2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D"
    "670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9"
    "DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF",
    16,
)
_RFC3526_MODP_2048_Q = (_RFC3526_MODP_2048_P - 1) // 2


def _hash_to_quadratic_residue(kind: str, raw_value: str) -> int:
    """Hash entity to the prime-order-q subgroup via h = SHA256(kind:val)^2 mod p."""
    normalized = f"{kind.strip().lower()}:{(raw_value or '').strip().lower()}".encode("utf-8")
    digest_int = int.from_bytes(hashlib.sha256(normalized).digest(), "big") % (_RFC3526_MODP_2048_P - 2)
    base = digest_int + 2  # ensure base >= 2
    return pow(base, 2, _RFC3526_MODP_2048_P)


class DHPSIParty:
    """Independent bank party participating in commutative MODP-2048 DH-PSI (zero shared secret)."""

    def __init__(self, party_id: str, private_exponent: int | None = None) -> None:
        import secrets

        self.party_id = party_id
        if private_exponent is not None:
            exp = int(private_exponent) % (_RFC3526_MODP_2048_Q - 2)
            self._k = exp + 2
        else:
            self._k = secrets.randbelow(_RFC3526_MODP_2048_Q - 2) + 2

    def blind_entity(self, kind: str, raw_value: str) -> int:
        """First-round blind: compute h^k mod p."""
        h = _hash_to_quadratic_residue(kind, raw_value)
        return pow(h, self._k, _RFC3526_MODP_2048_P)

    def double_blind(self, blinded_value: int) -> int:
        """Second-round commutative blind: compute (h^{k_other})^{k_self} mod p."""
        return pow(int(blinded_value), self._k, _RFC3526_MODP_2048_P)


def dh_psi_check_intersection(
    bank_a_party: DHPSIParty,
    bank_b_party: DHPSIParty,
    bank_a_iocs: list[tuple[str, str]],
    bank_b_queries: list[tuple[str, str]],
) -> dict[str, Any]:
    """Execute 2-party commutative DH-PSI without sharing plaintext IOCs or any common pepper.

    Returns intersection count and matched query indices (never exposing unmatched IOCs).
    """
    # Round 1: Bank A blinds its IOC set with k_A; Bank B blinds its query set with k_B
    a_round1 = [bank_a_party.blind_entity(kind, val) for kind, val in bank_a_iocs]
    b_round1 = [bank_b_party.blind_entity(kind, val) for kind, val in bank_b_queries]

    # Round 2: each party re-blinds the other's elements so both reach h^{k_A * k_B} mod p
    a_double = {bank_b_party.double_blind(x) for x in a_round1}
    b_double = [bank_a_party.double_blind(y) for y in b_round1]

    matched_indices = [idx for idx, tok in enumerate(b_double) if tok in a_double]
    return {
        "protocol": "DH-PSI-RFC3526-MODP-2048",
        "shared_pepper_used": False,
        "parties": [bank_a_party.party_id, bank_b_party.party_id],
        "bank_a_set_size": len(bank_a_iocs),
        "bank_b_query_size": len(bank_b_queries),
        "intersection_count": len(matched_indices),
        "matched_query_indices": matched_indices,
        "plaintext_pii_exposed": False,
    }
