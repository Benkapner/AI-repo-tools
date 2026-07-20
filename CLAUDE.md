# AI Repo Tools

## Overview

AI-powered release agent for GitHub repositories. Analyzes merged PRs, proposes changelog entries and version bumps, and publishes releases via GitHub Actions.

## Development

- Language: Go
- Build: `make build`
- Run tests: `make test`

## Architecture

- `cmd/` - CLI entry point (`art` binary)
- `internal/` - Core logic (release analysis, GitHub API, Vertex AI client)
- `prompts/` - LLM prompt templates for release analysis
- `caller-template/` - Reusable GitHub Actions workflow template
- `scripts/` - Helper scripts
