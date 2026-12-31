---
version: 1.0.0
displayName: GitHub issue labeled
triggers:
  - provider: github
    event: issue_labeled
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
  - provider: github
    event: issue_created
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
---
