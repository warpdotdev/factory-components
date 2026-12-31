---
version: 1.0.0
displayName: GitHub mentions and assignments
enabled: false
triggers:
  - provider: github
    event: issue_mentioned
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
  - provider: github
    event: pull_request_mentioned
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
  - provider: github
    event: issue_assigned
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
  - provider: github
    event: pull_request_assigned
    filter:
      labels:
        - "{{factory.label}}"
      repos:
        - "{{factory.repositories}}"
---
