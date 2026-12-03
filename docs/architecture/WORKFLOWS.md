# ScamLens_AI Workflow Diagrams

## Authentication activity

```mermaid
flowchart TD
  Start([Start]) --> Form[Submit sign-in form]
  Form --> Validate[Validate email, password, and role]
  Validate --> Lookup[Lookup active SQLite account]
  Lookup --> Check{Role and password match?}
  Check -->|No| Limit{10 failures in 15 minutes?}
  Limit -->|Yes| Block[Return generic invalid-login result]
  Limit -->|No| Record[Record failed attempt]
  Record --> End([End])
  Check -->|Yes| Clear[Clear failed-attempt record]
  Clear --> Session[Create hashed server session]
  Session --> Router[Route by account role]
  Router --> End
```

## Candidate prediction workflow

```mermaid
sequenceDiagram
  participant C as Candidate
  participant S as Streamlit
  participant P as Preprocessor
  participant M as Frozen model
  participant DB as SQLite

  C->>S: Submit job posting
  S->>P: Clean and validate text
  P->>M: Send combined_text
  M-->>S: Calibrated probability
  S->>S: Apply selected threshold
  S->>DB: Store candidate-owned result
  DB-->>S: Confirm persistence
  S-->>C: Show prediction and indicators
```

## Candidate report generation

```mermaid
sequenceDiagram
  participant C as Candidate
  participant S as Streamlit
  participant DB as SQLite
  participant PDF as ReportLab

  C->>S: Open history report
  S->>DB: Fetch report only for authenticated Candidate
  DB-->>S: Stored report fields
  S-->>C: Show historical report
  C->>S: Request PDF
  S->>PDF: Render stored fields
  PDF-->>C: Download PDF
```

## Company job management

```mermaid
sequenceDiagram
  participant C as Company
  participant S as Streamlit
  participant DB as SQLite

  C->>S: Submit job data
  S->>S: Validate fields and duplicate key
  S->>DB: Insert with authenticated company_id
  DB-->>S: Confirm or return existing ID
  C->>S: Edit, activate, deactivate, close, or delete
  S->>DB: Mutate only matching company_id
  DB-->>S: Confirm ownership and status
  S-->>C: Show success or error
```

## Admin analytics

```mermaid
flowchart TD
  Login([Admin login]) --> Verify[Verify active Admin role]
  Verify --> Filters[Apply date, prediction, role, and search filters]
  Filters --> SQL[Run parameterized SQLite aggregations]
  SQL --> Metrics[Summary cards and charts]
  Metrics --> Activity[Recent activity tables]
  Activity --> UserManagement[Optional account management]
  UserManagement --> Confirm{Status change confirmed?}
  Confirm -->|Yes| Update[Transactionally update account]
  Confirm -->|No| Display[Keep existing state]
  Update --> Display
