# Contributing

Read the [protocol](docs/methodology.md) and [run submission guide](docs/submission.md).

For code changes, run `make install` and `make verify site`. Unit tests use simulated providers. The site test exercises the actual JavaScript renderer when Node is installed. Tests and dry runs require no provider credentials.

For results, publish the original receipts. Regenerate tracked views with `make leaderboard`. The builder rejects duplicate configurations and verifies the adaptive path from raw answers. Changes to tasks, scoring or the sampling policy require an explicit version and comparability review.
