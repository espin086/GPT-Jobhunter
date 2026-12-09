## ADDED Requirements

### Requirement: CI installs the declared dependencies

The build job SHALL install the app's dependencies from `pyproject.toml` on a Python version the project supports.

#### Scenario: Test modules import

- **WHEN** the build job runs pytest
- **THEN** no test module fails to import because a dependency declared in `pyproject.toml` is missing
