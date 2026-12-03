# ScamLens_AI Database Data Flow

```mermaid
flowchart LR
  Candidate[Candidate] -->|credentials| Auth[Authentication service]
  Company[Company] -->|profile and jobs| CompanyService[Company data service]
  Candidate -->|posting and chat| CandidateService[Candidate data service]
  Admin[Admin] -->|filters and account actions| AdminService[Admin data service]

  Auth --> Users[(users and auth_sessions)]
  CandidateService --> Analyses[(analyses)]
  CandidateService --> Bookmarks[(analysis_bookmarks)]
  CandidateService --> Chat[(chat_messages)]
  CompanyService --> Listings[(job_listings)]
  AdminService --> Users
  AdminService --> Analyses

  Users --> Auth
  Analyses --> Candidate
  Bookmarks --> Candidate
  Chat --> Candidate
  Listings --> Company
  Users --> Admin
  Analyses --> Admin
```
