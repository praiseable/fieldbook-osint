# Security and data handling

Run locally on Windows under a dedicated account. Bind to loopback. Do not expose the application through port forwarding or a shared network service. Browser pairing protects the local API. A process running as the same user can still access local files. The active SQLite database is readable by that account.

Use synthetic data for development. Keep real source files, identities, credentials, environment files, SQLite databases, snapshots, contact files, exports and browser session links outside version control. Encrypt and control backups separately. Keep private client records separate from public source searches.

Use authorized provider accounts only and confirm expected costs. Never log request URLs containing tokens. Worker subprocesses enforce limits but do not provide operating-system isolation. Only parse files from trusted sources. Shared terms or identifiers do not establish ownership or identity.

Privately notify the repository owner about a suspected issue. Include the affected version, sanitized reproduction and expected behavior. Never post secrets, personal records or live case IDs. Revoke an exposed key before attempting history cleanup.
