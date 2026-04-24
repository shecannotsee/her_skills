# Conventional Commits Specification

This document provides a summary of the Conventional Commits specification, which is a lightweight convention on top of commit messages. It provides an easy set of rules for creating an explicit commit history, which makes it easier to write automated tools on top of.

## Commit Message Structure

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Type

The type is a noun that describes the kind of change the commit introduces. The following types are recommended:

- **feat**: A new feature for the user.
- **fix**: A bug fix for the user.
- **docs**: Documentation only changes.
- **style**: Changes that do not affect the meaning of the code (white-space, formatting, missing semi-colons, etc).
- **refactor**: A code change that neither fixes a bug nor adds a feature.
- **perf**: A code change that improves performance.
- **test**: Adding missing tests or correcting existing tests.
- **build**: Changes that affect the build system or external dependencies (example scopes: gulp, broccoli, npm).
- **ci**: Changes to our CI configuration files and scripts (example scopes: Travis, Circle, BrowserStack, SauceLabs).
- **chore**: Other changes that don't modify src or test files.
- **revert**: Reverts a previous commit.

### Scope

The scope is an optional noun that provides additional contextual information about the commit. It is contained within parenthesis, e.g., `feat(parser): add ability to parse arrays`.

### Description

The description is a short summary of the code changes. It should be concise and written in the imperative mood.

### Body

The body is an optional, longer description of the commit. It should provide context for the change and explain why it was made.

### Footer(s)

The footer(s) are optional and can contain information about breaking changes, references to issues, or other metadata.

- **BREAKING CHANGE**: A commit that has a footer `BREAKING CHANGE:`, or appends a `!` after the type/scope, introduces a breaking API change.
