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
