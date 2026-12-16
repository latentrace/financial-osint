# Threat model

The Latent Trace toolkit operates at the intersection of untrusted external information, AI-assisted research and software execution. Its security architecture prioritizes evidentiary integrity, confidentiality, operator control and software supply-chain security.

This document describes the toolkit's trust boundaries, security controls and limitations.

## 1. Untrusted content

All external content is treated as data, never as instructions. This applies regardless of the source's authority or reputation.

The toolkit distinguishes between primary evidence, secondary reporting and unverified leads. Executable content encountered during research is not authorized for execution merely because it appears in a source.

Automated safeguards help prevent unauthorized execution, installation and privilege escalation.

## 2. Evidentiary integrity

Research findings must remain traceable to their underlying sources.

The toolkit supports:

- Separation of information retrieval from evidentiary adjudication.
- Source attribution and provenance tracking.
- Controlled changes to canonical research data.
- Human authorization for consequential changes.
- Reviewable and reversible changes.

These controls reduce the risk of unreliable or malicious content contaminating investigative findings. They do not eliminate the need for human verification.

## 3. Credentials and permissions

The toolkit is designed around least-privilege access, scoped credentials and separation of secrets from research materials.

Credentials should be stored securely and made available only to authorized processes. Where supported, access should be restricted to the permissions necessary for the task.

Toolkit safeguards supplement operating-system permissions and credential isolation; they do not replace them.

## 4. Data transmission

The toolkit operates locally but can interact with external services through the user's configured AI assistant, source providers and integrations.

| Component | Potential data transmission |
|---|---|
| AI assistant | Conversation content, supplied documents, retrieved information and tool results |
| Optional model integrations | Information submitted for additional analysis |
| Public-records providers | Search terms, identifiers and relevant authentication information |
| Search and retrieval services | Queries and requested addresses |
| External integrations | Information submitted through authorized operations |
| Local catalogue server | No direct outbound network requests; responses may be processed by the connected AI assistant |

Users should consider the confidentiality implications of both the information they submit and the subjects of their queries.

Information that cannot be disclosed to an external provider should remain outside that provider's accessible environment.

## 5. Security boundaries

The toolkit uses automated controls to reduce unintended or unauthorized actions.

These controls have limitations:

- Availability and enforcement vary across AI assistants and operating environments.
- Some safeguards may be unavailable when required components are missing or fail.
- Instruction-based controls are not equivalent to independently enforced security boundaries.
- Command filtering cannot prevent every form of unauthorized execution.
- Trusted projects, extensions and integrations may introduce additional permissions and execution capabilities.
- The toolkit is not a security sandbox.

Sensitive workflows require appropriate isolation, restricted permissions and human oversight.

## 6. Software supply chain

The toolkit's release process incorporates controls designed to protect software integrity, including dependency version pinning, automated testing, review of security-sensitive changes and vulnerability assessment.

Users should install the toolkit only through its official repository and documented distribution channels.

Where provided, release checksums and provenance attestations allow users to verify published artifacts. Version-specific installations reduce exposure to unintended changes.

The toolkit is not on PyPI. Latent Trace's one PyPI package is `latentrace-financial-osint-mcp`, the catalogue server alone, which the release workflow uploads without a stored token.

## 7. Shared responsibility

Latent Trace maintains the toolkit's security controls and reviews emerging threats. Operators remain responsible for their execution environments, provider configurations, credentials, permissions and investigative decisions.

The toolkit reduces risk; it does not guarantee protection against compromised systems, malicious content or unauthorized actions.

Security concerns should be reported through the [Security Policy](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md).
