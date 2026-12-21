# Contributing

1. Work from a clean branch off main. Use the synthetic cases and separate credentials. Keep the existing Research desk, Research Library and monitor layouts stable.
2. Describe the use case, source permissions, data leaving the laptop, failure behavior and cost. Separate indexed content, manual links and direct results. Never label a configured setting as a successful live check.
3. Write tests for the happy path, no key, invalid access, throttling, malformed data, cancellation and secret redaction where applicable. Run Verify-Team.ps1 and the portable smoke check.
4. Inspect every staged path. Exclude local archives, case evidence, secrets and unrelated edits. Include an update to the guides if setup or operator behavior changed.
5. Request review of the narrow change. Explain the test evidence and remaining limitations in the pull request. Use only synthetic screenshots.

The first integration work is in [the backlog](docs/ROADMAP.md). Coordinate on provider scopes before consuming a quota.
