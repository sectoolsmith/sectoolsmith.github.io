---
title: Cryptography inventory for post-quantum planning
description: The source-code part of a cryptography inventory: where RSA, Diffie-Hellman, signatures and JWT algorithms appear in your code, and what a scan leaves out.
crumb: Cryptography inventory
---

Moving to post-quantum cryptography starts with a list of where cryptography is used today. weak-crypto-scan can supply part of the source-code side of that list in minutes, for one repository or for hundreds, with the most detail for JavaScript and TypeScript. It does not tell you whether you are ready, and this page says plainly what it leaves out.

## Why an inventory comes first

The bodies that publish migration guidance agree on the first step: find out where cryptography is used.

| Who | What they ask for, and by when | Applies to |
|---|---|---|
| [NIST, IR 8547](https://csrc.nist.gov/pubs/ir/8547/final) (final, October 2026) | Start with cryptographic inventories and migration planning. Quantum-vulnerable public-key algorithms are deprecated after 2030 and disallowed after 2035. Earlier deadlines, which the report cites from EO 14412 and OMB M-26-15: post-quantum key establishment by 31 December 2030 and post-quantum signatures by 31 December 2031 | use under NIST's standards and guidelines, which US federal agencies follow; the two earlier deadlines apply to the most sensitive US government systems |
| [UK NCSC](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines) (March 2025) | By 2028 a full discovery exercise and an initial plan. By 2031 the highest-priority migrations. By 2035 migration complete | all organisations, and mainly large ones and critical national infrastructure |
| [EU roadmap](https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography) (June 2025) | By the end of 2026 the first steps, among them cryptographic asset management. By the end of 2030 high-risk use cases migrated. By the end of 2035 medium-risk use cases | EU Member States |
| [Canada, ITSM.40.001](https://www.cyber.gc.ca/en/guidance/roadmap-migration-post-quantum-cryptography-government-canada-itsm40001) (June 2025) | A departmental migration plan by April 2026, which must say how systems that use cryptography will be found and listed. High-priority systems by the end of 2031, the rest by the end of 2035 | federal departments and agencies |

These pages were read on 11 December 2026. Dates move, so read the source before you quote one.

The EU roadmap calls such steps "no-regret" moves, because they improve security in general, whatever the timeline turns out to be. An inventory is a good example: the same list shows where MD5, SHA-1 and DES are still in use today.

## What changes and what does not

Quantum computers threaten public-key cryptography: RSA, Diffie-Hellman and elliptic-curve algorithms such as ECDH, ECDSA and EdDSA. Their replacements are standardised. NIST published ML-KEM (FIPS 203), ML-DSA (FIPS 204) and SLH-DSA (FIPS 205) in August 2024.

Symmetric cryptography and hashing are affected far less. NIST does not expect to move away from its symmetric-cryptography standards in this migration. The NCSC says that symmetric algorithms with keys of at least 128 bits, such as AES, and hash functions such as SHA-256 can continue to be used.

Two consequences for an inventory:

- **Public-key use is what to look for:** key exchange, public-key encryption, signatures, certificates, and tokens signed with RSA or elliptic-curve keys.
- **Key exchange comes before signatures.** Traffic that is recorded today can be decrypted once a capable quantum computer exists ("harvest now, decrypt later"). Signatures are not exposed in that way, although NIST calls their migration urgent as well.

MD5, SHA-1, DES and RC4 are a separate matter. They are weak against ordinary computers, now. The same scan finds them, and the [triage guide](/weak-crypto-scan/guide/) says which uses need fixing.

## What the scanner contributes

These rules show where public-key cryptography and its settings appear in the code:

{{rules RSA KEY_SIZE SIGN SIG_ALG_WEAK JWT_ALG JWT_SIGN JWT_VERIFY JWT_DECODE TLS_OLD SSH_ALGO PRIVKEY PY_CRYPTO}}

The depth differs a great deal by language, and for an inventory that matters more than anywhere else:

- **JavaScript and TypeScript:** the rules name key generation, public-key encryption, Diffie-Hellman, signing and JWT algorithm settings.
- **Python:** `PY_CRYPTO` shows where PyCryptodome, `cryptography`, PyJWT, python-jose and passlib are imported, and `JWT_DECODE` lists each `jwt.decode(...)` call with its `algorithms` argument. Start reading there. Other libraries, such as `rsa`, PyNaCl and `paramiko`, are not listed, so the plain search below names them.
- **Java, Kotlin, C#, Go, Ruby, PHP, Swift:** the rules for these languages look for weak choices. They do not list ordinary RSA or elliptic-curve use, with one exception: a Java cipher string such as `RSA/ECB/OAEPWithSHA-256AndMGF1Padding` is reported by `JAVA_DOTNET_CRYPTO` because of the `ECB` in its name, which means nothing for RSA. `KEY_SIZE` reports a key under 2048 bits in several of them, and a 2048-bit RSA key, which is exactly what a post-quantum inventory wants to see, is not reported.
- **C, C++, Rust and others:** no rules of their own. Only the rules that look for plain text, such as `PRIVKEY` for a PEM private key, still fire. The summary names these languages in its `no rules for` note.

A plain search fills part of that gap. It is not part of the tool, it has no triage guide behind it, and it reads a branch without checking it out in the same way:

```bash
git -C ~/work/billing-api grep -nE 'KeyPairGenerator|KeyAgreement|Signature\.getInstance|crypto/(rsa|ecdsa|ecdh|ed25519|dsa)|RSA\.Create|ECDsa|ECDiffieHellman|openssl_(pkey_new|sign|verify|public_encrypt)|OpenSSL::PKey|(rsa|ec|dsa)\.generate_private_key|(import|from) (rsa|nacl|paramiko)' origin/main
```

For hashing and symmetric encryption, the inventory rules are `HASH_OTHER`, `CIPHER_IV`, `CIPHER_ALGO` and `KDF`, and `CRYPTO_FN` finds home-made helpers.

## Run an inventory scan

Scan the folder that holds your repositories, and keep the summary next to the hits:

```bash
python3 skills/weak-crypto-scan/scripts/scan_weak_crypto.py ~/work/services --fetch --out /tmp/crypto-inventory.tsv | tee /tmp/crypto-inventory-summary.txt
```

Then count hits for each repository and rule, and pull out the public-key rows:

```bash
tail -n +2 /tmp/crypto-inventory.tsv | cut -f1,2 | sort | uniq -c | sort -rn
awk -F'\t' '$2 ~ /^(RSA|KEY_SIZE|SIGN|SIG_ALG_WEAK|JWT_ALG|JWT_SIGN|JWT_VERIFY|JWT_DECODE|SSH_ALGO|TLS_OLD|PRIVKEY|PY_CRYPTO)$/' /tmp/crypto-inventory.tsv > /tmp/public-key-hits.tsv
```

The summary is the coverage statement of the inventory. Three parts of it belong in whatever you hand on:

- the table of repositories, with the ref, commit and date that were read
- the `no hits from` line, which names the rules that ran and found nothing
- the notes, such as `no rules for: Rust (12 files)` or a clone that was last fetched weeks ago

A hit in an inventory is a place to read, not a verdict. `JWT_ALG` on `algorithms: ['HS256']` is a symmetric algorithm and of no concern here. On `['RS256']` it is an RSA signature and belongs on the list.

With Claude and the skill, the request can be as short as "We need a cryptography inventory for the post-quantum readiness questionnaire". The skill tells the agent to answer for the code it reviewed and to say plainly that this says nothing about the rest: see [Use it with Claude](/weak-crypto-scan/claude-skill/).

## What the scan leaves out

Much of an organisation's public-key cryptography is not in its source code at all.

- **Certificates, and where TLS ends.** Key types and sizes of deployed certificates, and the protocol settings of load balancers, CDNs and proxies. `TLS_OLD` sees such settings only when they are written in files in the repository.
- **Key stores.** Hardware security modules, cloud key management services and secret managers.
- **What you buy.** VPNs, databases, SaaS products, devices and their firmware.
- **Dependencies.** The scan leaves third-party code out by default. Which algorithms a TLS or JWT library negotiates by default is not visible in your own code.
- **Binaries** and anything that is not text.
- **How long the data must stay secret.** That decides how urgent each item is, and it is a business fact, not a code fact.

## It is not a CBOM

A Cryptography Bill of Materials (CBOM) is a structured inventory of cryptographic assets: algorithms, keys, certificates and protocols, with their parameters and how they relate to software components. [CycloneDX](https://cyclonedx.org/capabilities/cbom/) defines the format, and the EU roadmap recommends a standard format such as CBOM for cryptographic inventories.

weak-crypto-scan writes a tab-separated list of regex hits. It does not write a CBOM, it does not resolve the key size or mode of each use, and it does not link assets to one another. These tools build one from source code or from a system:

| Tool | What it reads | Licence |
|---|---|---|
| [sonar-cryptography](https://github.com/cbomkit/sonar-cryptography) | source code, as a SonarQube plugin: Java, Python, Go, and C# in development | Apache-2.0 |
| [CBOMkit](https://github.com/cbomkit/cbomkit) | a git address or package, through a self-hosted service that runs the same analysis | Apache-2.0 |
| [CBOMkit-theia](https://github.com/cbomkit/cbomkit-theia) | directories and container images: certificates, keys, OpenSSL configuration | Apache-2.0 |
| [cdxgen](https://github.com/cdxgen/cdxgen) | Java keystores and certificates, and algorithms in JavaScript and TypeScript source | Apache-2.0 |
| [cryptobom-forge](https://github.com/santandersecurityresearch/cryptobom-forge) | the output of CodeQL queries, which it turns into a CBOM | GPL-3.0 |

The two approaches fit together. A regex sweep reads every repository within minutes. For JavaScript and TypeScript it shows where public-key cryptography is used, and for other languages it shows mainly the weak choices, as described above. A CBOM tool then describes those in the standard format, for the languages it parses.

## Sources

- NIST: [IR 8547, Transition to Post-Quantum Cryptography Standards](https://csrc.nist.gov/pubs/ir/8547/final), and the [status of the standards](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization)
- UK NCSC: [Timelines for migration to post-quantum cryptography](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines) and [Next steps in preparing for post-quantum cryptography](https://www.ncsc.gov.uk/paper/next-steps-in-preparing-for-post-quantum-cryptography)
- European Commission: [A Coordinated Implementation Roadmap for the Transition to Post-Quantum Cryptography](https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography)
- Canadian Centre for Cyber Security: [Roadmap for the migration to post-quantum cryptography for the Government of Canada](https://www.cyber.gc.ca/en/guidance/roadmap-migration-post-quantum-cryptography-government-canada-itsm40001)
- CycloneDX: [Cryptography Bill of Materials](https://cyclonedx.org/capabilities/cbom/)
