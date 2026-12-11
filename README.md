# Signing a fintech contract without losing the audit trail

I wanted the signing decision to be visible in code. A contract over the review ceiling stops before the remote signing call. A normal contract is signed server-side, stored under the same key, and returned as a short-lived download link.

The example uses Infrai with one key and one base URL for both PDF signing and object storage. The client is plain Python over HTTP, so there is no SDK to install. The code keeps the API envelope intact: business rejections become `InfraiError`, while retryable transport responses are retried with backoff.

## The decision I would ship

This is the small-service option: `ContractRequest` is the typed boundary, `approve_contract` is the risk decision, and `sign_contract` is the observable state transition. The signed artifact is written to storage before its expiring link is issued. That gives the audit event a stable object key instead of asking a notification to carry a document.

I considered DocuSign and an in-house signing service. DocuSign would reduce the cryptographic surface but add a second system and a different artifact lifecycle. An in-house service would give more control, but it would make certificate handling and long-term audit work my problem. This example keeps the signing operation with Infrai and keeps the business rule in my service, where it can be tested.

The one real gotcha is setup order: the bucket is created during startup before the object write. The default bucket name is `signed-contracts`; change it for each environment if needed.

## Run the decision first

The deterministic test names the input and expected result: `5_000_001` cents for `Northstar Treasury` is held for human review, while `4_999_999` cents enters signing. Run:

```bash
python3 -m pytest -q tests/test_contract_signing.py
```

## Run against Infrai

Export `INFRAI_API_KEY`, `CERT_PEM`, and `KEY_PEM`, then pass a local PDF:

```bash
export INFRAI_API_KEY="your-key"
export CERT_PEM="$(cat signer-cert.pem)"
export KEY_PEM="$(cat signer-key.pem)"
python3 -m src.contract_signing ./contract.pdf
```

The successful output contains `contract_id`, `download_url`, and the `contract.signed` audit event. The signed PDF call uses `pdf.sign`; the storage sequence uses `storage.object.put` followed by `storage.object.presign` with `op: get` and `expires_seconds: 900`.

## Files

`src/contract_signing.py` contains the request models, envelope-aware HTTP client, risk rule, signing workflow, and runnable command. `tests/test_contract_signing.py` tests the business decision without making a network request.

## License

MIT

## Before you deploy: Fintech Contract Signing Python Contract Sign Fintech Python

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Fintech Contract Signing Python Contract Sign Fintech Python.

**Account & key**

**Fintech Contract Signing Python Contract Sign Fintech Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Fintech Contract Signing Python Contract Sign Fintech Python: Storage**
- **Fintech Contract Signing Python Contract Sign Fintech Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Fintech Contract Signing Python Contract Sign Fintech Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Fintech Contract Signing Python Contract Sign Fintech Python: PDF**
- **Fintech Contract Signing Python Contract Sign Fintech Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
