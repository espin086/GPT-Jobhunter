#!/usr/bin/env bash
# Exercise the workflow shell with a fake GitHub CLI. No network or credentials.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for job in release-check release; do
  awk -v name="$job:" '
    /^  [a-z-]+:$/ { selected=($1==name); body=0 }
    selected && /^        run: \|$/ {body=1; next}
    body {sub(/^          /,""); print}
  ' .github/workflows/images.yml > "$work/$job"
  test -s "$work/$job"
done
cd "$work"
export GITHUB_REPOSITORY=fixture/project BEFORE=base GITHUB_SHA=merged TAG=v.0.7.0
export APP=app-digest MCP=mcp-digest GITHUB_OUTPUT="$work/output"
export change=modified result=failure existing=other
sleep() { :; }
gh() {
  case "$*" in
    *compare*) printf '{"files":[{"filename":"releases/v.0.7.0.md","status":"%s"}]}' "$change" ;;
    *actions/runs*head_sha=merged)
      printf '{"workflow_runs":[{"path":".github/workflows/python_application.yml","conclusion":"%s"},
        {"path":".github/workflows/mcp-server.yml","conclusion":"success"},
        {"path":".github/workflows/repo-hygiene.yml","conclusion":"success"},
        {"path":".github/workflows/secret-scan.yml","conclusion":"success"}]}' "$result" ;;
    *matching-refs*) printf '[{"ref":"refs/tags/v.0.7.0","object":{"sha":"%s"}}]' "$existing" ;;
    *contents/releases/*ref=merged) echo "Test notes" ;;
    "release view "*) return 0 ;;
    "release create v.0.7.0 "*"--target merged "*) echo published >> calls ;;
    *) echo "Unexpected command" >&2; return 1 ;;
  esac
}
export -f gh sleep
change=modified result=success bash release-check
test ! -s output
if change=added result=failure bash release-check >/dev/null; then exit 1; fi
test ! -s output
change=added result=success bash release-check
grep -qx 'tag=v.0.7.0' output
if existing=other bash release >/dev/null; then exit 1; fi
existing=merged bash release
test ! -e calls
existing='' bash release
grep -q 'app-digest' notes.md
grep -q 'mcp-digest' notes.md
grep -qx published calls
echo 'Release workflow tests passed'
