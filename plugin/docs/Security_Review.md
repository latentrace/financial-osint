# Security review

Latent Trace maintains a security review process for its open-source toolkit, covering the software itself, its dependencies, its distribution mechanisms and the protection of user and partner information.

The toolkit underwent three security review passes between November and December 2026. Reviews are repeated at significant releases and in response to emerging threats.

## Review scope

- Software supply chain and release integrity
- Dependency vulnerabilities
- Credential handling and data privacy
- Command execution and agent security
- Prompt injection and untrusted content
- Repository and distribution controls
- Separation of public software from confidential investigative materials

## Methodology

The review combined source code inspection, automated security scanning, adversarial testing, separate agent-assisted review passes, dependency advisory checks and release validation.

Security detection mechanisms were tested against deliberately introduced vulnerabilities to verify their effectiveness. Remediated findings were incorporated into regression tests where applicable.

## Findings

Every critical finding identified in review has been remediated. Open and accepted findings are tracked privately, each with its rationale. A limitation that a user needs to know about before running the toolkit is stated in the [threat model](Threat_Model.md) and on the [precautions page](precautions.md).

Remediation has strengthened dependency security, release integrity, credential handling, input validation, execution safeguards and privacy protections.

## Release validation

Release-candidate testing included:

- Installation and execution in an isolated environment without credentials.
- Inspection of packaged software and build reproducibility.
- Dependency checks against known vulnerability databases.
- Network activity inspection.
- Testing against malicious content and command injection.
- Regression testing of security controls.

No connections to Latent Trace infrastructure were observed during the monitored release-candidate tests.

These reviews provide evidence about the controls and conditions tested. They do not constitute independent security certification or guarantee the absence of vulnerabilities.

## Privacy and confidentiality

The public toolkit is separated from Latent Trace's investigative records, partner communications and internal operational materials.

Public releases are screened for confidential information, credentials, identifying metadata and unintended disclosures.

## Ongoing security

Security findings, remediation decisions and outstanding verification requirements are maintained internally. Vulnerability details are disclosed when doing so supports user protection and responsible disclosure.

Users can inspect the public source code, review automated tests and verify published release artifacts.

To report a vulnerability, please follow our [Security Policy](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md)
