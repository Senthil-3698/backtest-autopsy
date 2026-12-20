# Security Policy

## Supported versions

Only the default branch is currently maintained; no released versions are available yet.

## Reporting a vulnerability

Please do not report exploitable vulnerabilities in a public issue. Use GitHub's private vulnerability reporting for this repository when available. Include affected component, impact, and a minimal reproduction that does not contain real customer or financial data. If private reporting is unavailable, contact the repository maintainers privately through GitHub.

## Data protection

The initial API processes submitted returns in memory and does not persist them. PostgreSQL is provisioned for local development only and is not connected to the API. Do not submit sensitive financial records, credentials, or personally identifiable information. Before any upload, persistence, or multi-user functionality is added, the project must define retention, access control, encryption, deletion, and incident-response requirements.

Never commit secrets. Use environment variables for local configuration and keep `.env` out of version control. The example database credentials are for local development only.
