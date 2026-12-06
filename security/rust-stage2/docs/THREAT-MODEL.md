# Security boundary review / not a production security assessment

Assets: personal files, identity and signing keys, update authorization, app isolation, integrity of device boot. Adversaries: compromised download server, unsigned/modified payload, stolen signing key, malicious application, offline password guesser, malicious RPC, physical device attacker. No assurance against compromised kernel, bootloader, root, malicious local policy provisioning, compromised required quorum, or physical flash access.

| Threat | Candidate control | Remaining gate |
|---|---|---|
| Changed release bytes | SHA-256 and strict Ed25519 | Verify exact installed bytes, boot enforcement |
| Single stolen release key | Distinct threshold signatures | Independent key custody, rotation and revocation |
| Replay/downgrade | Scoped version vs supplied floor, expiry | Protected durable floor and clock, rollback policy |
| Cross-role replay | Domain + role + product + target + epoch | Trusted root provisioning |
| Rogue chain RPC | Reject all claims by default | Validated light-client/proof protocol and governance |
| File tampering/guessing | AEAD, salted memory-hard KDF | Password quality, rate limits, resource/concurrency bounds, storage hygiene |
| Malicious app | Deny-by-default model | Actual process isolation, IPC authorization and enforcement |
| Physical compromise | No hardware claim | Bootloader/TEE analysis and actual device tests |

No key, seed, password, file or private device identifiers are published on-chain. No use of chain address as proof of identity. Never consider this library to be a privileged boundary until secure callers and platform controls are implemented. No automatic installation, service activation, network or device writes.
