# ScamLens_AI System Architecture

## Context and components

```mermaid
flowchart LR
  Candidate[Candidate]
  Company[Company]
  Admin[Admin]
  Streamlit[Streamlit app.py]
  Auth[Authentication and authorization]
  Services[Python database and UI services]
  Model[Frozen TF-IDF Linear SVM pipeline]
  Rules[Rule-based indicators]
  Assistant[Scripted chatbot]
  PDF[ReportLab PDF generator]
  SQLite[(SQLite database)]

  Candidate --> Streamlit
  Company --> Streamlit
  Admin --> Streamlit
  Streamlit --> Auth
  Auth --> SQLite
  Streamlit --> Services
  Services --> SQLite
  Streamlit --> Model
  Streamlit --> Rules
  Streamlit --> Assistant
  Streamlit --> PDF
  PDF --> Services
```

## Data flow level 0

```mermaid
flowchart LR
  Candidate[Candidate] -->|account, posting text, filters| System[ScamLens_AI]
  Company[Company] -->|profile, job data, filters| System
  Admin[Admin] -->|account actions, filters| System
  System -->|results, history, reports| Candidate
  System -->|profiles, jobs, analytics| Company
  System -->|analytics, user actions| Admin
```

## Data flow level 1

```mermaid
flowchart LR
  Users[User roles] --> Auth[Authenticate]
  Auth -->|authenticated role| Router[Streamlit role router]
  Router --> CandidateUI[Candidate modules]
  Router --> CompanyUI[Company modules]
  Router --> AdminUI[Admin modules]
  CandidateUI --> DB[(SQLite)]
  CompanyUI --> DB
  AdminUI --> DB
  CandidateUI --> Preprocess[Text preprocessing]
  Preprocess --> Model[Frozen calibrated model]
  Model --> Result[Prediction and probability]
  Rules[Rule indicators] --> Result
  Result --> DB
  Result --> History[Stored report]
  History --> PDF[PDF export]
```

## Use case overview

```mermaid
flowchart LR
  Candidate((Candidate))
  Company((Company))
  Admin((Admin))

  Candidate --> Register[Register and authenticate]
  Candidate --> Analyze[Analyze a job posting]
  Candidate --> History[View analysis history]
  Candidate --> Save[Bookmark and export reports]
  Candidate --> Chat[Use scripted chatbot]
  Candidate --> Profile[View account profile]

  Company --> CompanyAuth[Register and authenticate]
  Company --> CompanyProfile[Manage company profile]
  Company --> Jobs[Post and manage jobs]
  Company --> JobAnalytics[View job analytics]
  Company --> CompanyGuidance[View offline company guidance]

  Admin --> AdminAuth[Authenticate]
  Admin --> AdminAnalytics[View database analytics]
  Admin --> UserManagement[Search and manage users]
  Admin --> ModelStatus[View model status]
```

## Entity relationships

```mermaid
erDiagram
  USERS ||--o{ AUTH_SESSIONS : has
  USERS ||--o{ ANALYSES : owns
  USERS ||--o{ CHAT_MESSAGES : owns
  USERS ||--o{ JOB_LISTINGS : owns_as_company
  USERS ||--o{ ANALYSIS_BOOKMARKS : saves
  ANALYSES ||--o{ ANALYSIS_BOOKMARKS : referenced_by

  USERS {
    INTEGER id PK
    TEXT name
    TEXT email UK
    TEXT password_hash
    TEXT role
    TEXT status
    TEXT company_name
    TEXT company_description
    TEXT company_website
    TEXT company_industry
    TEXT company_location
    TEXT company_contact_email
    TEXT company_phone
    TEXT company_logo
  }
  AUTH_SESSIONS {
    TEXT token_hash PK
    INTEGER user_id FK
    TEXT created_at
    TEXT expires_at
  }
  ANALYSES {
    INTEGER id PK
    INTEGER user_id FK
    TEXT title
    TEXT company
    TEXT prediction
    REAL probability
    TEXT mode
    REAL threshold
    TEXT indicators_json
    TEXT inputs_json
    TEXT model_identifier
  }
  ANALYSIS_BOOKMARKS {
    INTEGER id PK
    INTEGER user_id FK
    INTEGER analysis_id FK
    TEXT created_at
  }
  CHAT_MESSAGES {
    INTEGER id PK
    INTEGER user_id FK
    TEXT message
    TEXT response
    TEXT created_at
  }
  JOB_LISTINGS {
    INTEGER id PK
    INTEGER company_id FK
    TEXT title
    TEXT description
    TEXT status
    TEXT category
    TEXT location
    TEXT employment_type
    TEXT work_mode
    REAL minimum_salary
    REAL maximum_salary
    TEXT application_deadline
    TEXT application_url
  }
  LOGIN_ATTEMPTS {
    INTEGER id PK
    TEXT email
    TEXT selected_role
    INTEGER succeeded
    TEXT attempted_at
  }
```
