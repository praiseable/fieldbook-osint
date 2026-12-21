# Development backlog

Use the [report](../output/Fieldbook-Team-Report.md) and [verification register](verification/README.md) for the baseline. Priorities are proposals for assigning work.

| Priority | Proposed owner | Deliverable | Acceptance |
|---|---|---|---|
| P0 | Release engineer | Validate a second Windows installation and add CI for tests with synthetic data | Verify-Team and the browser smoke test repeat from a fresh checkout without account credentials. |
| P0 | Product and integrations | Decide the 10 legacy Google search routes before January 1, 2027 | Document retirement or an approved migration. Label any alternate source accurately. [Service notice](https://developers.google.com/custom-search/v1/overview). |
| P0 | Security and privacy | Review third-party terms, exports, sample data and deletion policy | Document safe test data, retention, incident contacts, permitted use and the license decision. |
| P1 | Integrations | Review [MuckRock API v2](https://help.muckrock.com/API-19ef8892696381e88627c50e4ee90ed4) read access, eligibility and expiry | Two mapped paths. Verify one authorized public search with source links or record the blocker. No filing requests. |
| P1 | Integrations | Check CORE, OpenCorporates and remaining provider requirements | Track permissions, quotas, expiring tokens, failure behavior and evidence per connector. |
| P1 | QA | Reassess 11 access, connectivity and support limitations | Each has a dated test or a documented reason for continued unavailability. Preserve the 255 scope exclusions. |
| P1 | Monitoring | Test only approved social scopes, one network at a time | Identify direct vs indexed results, freshness and rate limits. Test failure and revocation. |
| P2 | Research | Assess entity links and English sentiment with a synthetic or permitted labeled set | Measure false links, precision and recall. Include ambiguity, sarcasm and negation. Preserve human review. |
| P3 | Platform | Assess a multi-user deployment separately | Authorize only after access controls, isolation, encrypted storage, recovery and load tests pass. |

The workstation will remain local until a separate hosting decision is made. Review rights before sharing a live report or committing a provider response.
