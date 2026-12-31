---
version: 1.0.0
displayName: Azure DevOps mentions and assignments
enabled: false
triggers:
  - provider: azure_devops
    event: pull_request_mentioned
  - provider: azure_devops
    event: work_item_mentioned
  - provider: azure_devops
    event: work_item_assigned
---
