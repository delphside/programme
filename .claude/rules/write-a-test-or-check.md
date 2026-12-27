---
paths:
  - "**/tests/**"
  - "**/test_*.py"
  - "**/*.bats"
  - "**/*.spec.ts"
---

# Rules that apply when writing or changing a test, a check or a gate

<!-- Written by scripts/docs/rules.py from config/rules/: change the rule there. -->

- **Test conditions derive from stated rules, not from the code.** An application's rules are stated in its documents, and the programme tooling's in the numbered ones. ([1.9](../../docs/1.9-testing-standards.md#the-test-policy))
- **A gate refuses and work stops; a check reports and a person decides.** ([1.2](../../docs/1.2-change-lifecycle.md#216-a-gate-refuses-a-check-reports))
- **A new check is shown to fail before it ships.** ([1.9](../../docs/1.9-testing-standards.md#a-new-check-is-shown-to-fail-before-it-ships))
