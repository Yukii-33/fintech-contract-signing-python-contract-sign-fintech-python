"""Server-side signing workflow for a small fintech contract service."""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ContractRequest:
    contract_id: str
    amount_cents: int
    counterparty: str
    pdf: bytes
    cert_pem: str
    key_pem: str
    reason: str = "Fintech contract approval"


@dataclass(frozen=True)
class SignedContract:
    contract_id: str
    object_key: str
    download_url: str
    audit_event: str


def approve_contract(request: ContractRequest) -> bool:
    """Keep high-value contracts human-reviewed before an irreversible sign."""
    return request.amount_cents <= 5_000_000 and bool(request.counterparty.strip())


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                if status >= 500:
                    if attempt == 3:
                        raise
                    time.sleep(2**attempt)
                    continue
                if status == 429:
                    if attempt == 3:
                        raise
                    delay = int(error.headers.get("Retry-After", 2**attempt))
                    time.sleep(delay)
                    continue
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("request attempts exhausted")

    def ensure_bucket(self, bucket: str) -> None:
        self.call("POST", "/v1/storage/bucket/create", {"name": bucket})

    def sign_pdf(self, request: ContractRequest) -> bytes:
        # canonical capability: infrai.pdf.sign
        envelope = self.call("POST", "/v1/pdf/sign", {
            "pdf": base64.b64encode(request.pdf).decode("ascii"),
            "cert_pem": request.cert_pem,
            "key_pem": request.key_pem,
            "reason": request.reason,
            "retention_days": 30,
        })
        signed = envelope.get("data", {}).get("pdf")
        if not isinstance(signed, str):
            raise InfraiError("SIGNED_PDF_MISSING", envelope.get("data"), 200)
        return base64.b64decode(signed)

    def store_and_link(self, bucket: str, key: str, signed_pdf: bytes) -> str:
        self.call("PUT", f"/v1/storage/object/put/{bucket}/{key}", {
            "data_base64": base64.b64encode(signed_pdf).decode("ascii"),
            "content_type": "application/pdf",
            "idempotency_key": str(uuid.uuid4()),
        })
        envelope = self.call("POST", f"/v1/storage/object/presign/{bucket}/{key}", {
            "op": "get",
            "expires_seconds": 900,
            "response_disposition": "attachment",
        })
        url = envelope.get("data", {}).get("url")
        if not isinstance(url, str):
            raise InfraiError("DOWNLOAD_LINK_MISSING", envelope.get("data"), 200)
        return url


def sign_contract(request: ContractRequest, client: InfraiClient, bucket: str = "signed-contracts") -> SignedContract:
    if not approve_contract(request):
        raise ValueError("manual review required for this contract")
    client.ensure_bucket(bucket)
    signed_pdf = client.sign_pdf(request)
    object_key = f"{request.contract_id}.pdf"
    link = client.store_and_link(bucket, object_key, signed_pdf)
    return SignedContract(request.contract_id, object_key, link, "contract.signed")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m src.contract_signing contract.pdf")
        return 2
    api_key = os.environ.get("INFRAI_API_KEY")
    if not api_key:
        print("INFRAI_API_KEY is required", file=sys.stderr)
        return 2
    pdf = Path(sys.argv[1]).read_bytes()
    request = ContractRequest("demo-contract", 125_000, "Acme Finance", pdf, os.environ["CERT_PEM"], os.environ["KEY_PEM"])
    result = sign_contract(request, InfraiClient(api_key))
    print(json.dumps({"contract_id": result.contract_id, "download_url": result.download_url, "audit_event": result.audit_event}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
