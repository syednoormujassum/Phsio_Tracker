<!--
Sync Impact Report:
- Version change: 0.0.0 → 1.0.0
- Modified principles: none (initial constitution)
- Added sections: Core Principles; Technology and Data Constraints; Development Workflow;
  Governance
- Removed sections: none
- Deferred TODOs:
  - TODO(RATIFICATION_DATE): Confirm the formal adoption date.
-->

# Attendance Tracker Constitution

## Core Principles

### I. Accuracy and Reliability

Attendance records MUST be accurate, consistently timestamped, and traceable to their source.
The system MUST prevent duplicate or conflicting check-ins and MUST make failures visible instead
of silently losing attendance data.

### II. Test-First Development (NON-NEGOTIABLE)

Every behavior change MUST begin with a focused test that demonstrates the required behavior.
The test MUST fail before implementation, then pass after implementation. Refactor only after the
test is green, while keeping the existing suite passing.

### III. Data Privacy and Access Control

The system MUST collect only attendance data needed for its declared purpose. Personal and
attendance data MUST be protected with appropriate authentication, authorization, encryption in
transport, and least-privilege access. Audit information MUST not expose sensitive values more
broadly than necessary.

### IV. Integration and Contract Testing

Changes at system boundaries MUST include contract or integration coverage for the affected
inputs and outputs. Authentication, storage, reporting, import, and export integrations MUST be
tested with both successful and failure scenarios.

### V. Simplicity and Maintainability

Solutions MUST favor the smallest design that satisfies the requirement. Complexity MUST be
documented and justified, dependencies MUST be introduced only for a clear need, and public
behavior MUST remain understandable and maintainable.

## Technology and Data Constraints

Implementation choices MUST support reproducible setup, automated verification, secure handling
of credentials, and backward-compatible data migrations. Secrets MUST NOT be committed to source
control. Production data MUST be preserved during migrations and must be backed up according to
the project's operational needs.

## Development Workflow

All changes MUST run the smallest relevant test set before merging and the complete applicable
suite before release. Pull requests MUST include the behavioral change, test evidence, security
considerations for data handling, and migration or rollback notes when applicable. Breaking
changes MUST be identified explicitly and coordinated through a documented migration plan.

## Governance

This constitution supersedes conflicting informal practices for this repository. Amendments
require a documented rationale, a version update, and review from the repository maintainers.
Constitution changes MUST update the Sync Impact Report and preserve the existing principle
structure unless a redefinition is intentional.

The constitution version MUST follow semantic versioning: MAJOR for incompatible principle or
governance redefinitions, MINOR for new principles or materially expanded requirements, and PATCH
for clarification or non-semantic wording changes. Compliance is reviewed for every specification,
plan, implementation, and pull request. Unjustified complexity or a governance exception MUST be
recorded in the relevant Spec Kit design artifacts.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): Confirm the formal adoption date. |
**Last Amended**: 2026-12-19
