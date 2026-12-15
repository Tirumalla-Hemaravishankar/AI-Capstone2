---
name: "speckit-specify"
description: "Create or update the feature specification from a natural language feature description."
argument-hint: "Describe the feature you want to specify"
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit"
  source: "templates/commands/specify.md"
  version: "1.4.9"
user-invocable: true
disable-model-invocation: false
---


Create an agent which will read the md files from folder "C:\Users\hemaravishankar.t\Documents\claims_intake" and will convert that into json format and validate all the fields, validate policy details against policyDetails table and validate provider details against providerDetails table and validate patient details against patientDetails table and finally generate a report in json format with all the valid and invalid fields.