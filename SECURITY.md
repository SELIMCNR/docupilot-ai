# Security Policy

## Supported release

The `0.1.x` series is the current development line.

## Reporting a vulnerability

Do not publish API keys, private documents, or exploitable details in a public issue. Contact the repository maintainer privately with a concise description and steps to reproduce.

## Deployment warning

This release does not include authentication, user accounts, tenant isolation, or per-document permissions. It is intended for local development and trusted environments. Do not expose the FastAPI or Streamlit services directly to the public internet. Use an authenticated reverse proxy and review storage permissions before any shared deployment.
