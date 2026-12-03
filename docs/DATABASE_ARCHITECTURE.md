# ScamLens_AI Database Architecture

```mermaid
erDiagram
  USERS ||--o{ AUTH_SESSIONS : owns
  USERS ||--o{ ANALYSES : owns
  USERS ||--o{ CHAT_MESSAGES : owns
  USERS ||--o{ ANALYSIS_BOOKMARKS : saves
  ANALYSES ||--o{ ANALYSIS_BOOKMARKS : referenced_by
  USERS ||--o{ JOB_LISTINGS : manages

  USERS {
    INTEGER id PK
    TEXT name
    TEXT email UK
    TEXT password_hash
    TEXT role
    TEXT status
    TEXT company_name
    TEXT created_at
  }
  AUTH_SESSIONS {
    TEXT token_hash PK
    INTEGER user_id FK
    TEXT expires_at
  }
  ANALYSES {
    INTEGER id PK
    INTEGER user_id FK
    TEXT prediction
    REAL probability
    TEXT mode
    REAL threshold
  }
  CHAT_MESSAGES {
    INTEGER id PK
    INTEGER user_id FK
    TEXT message
    TEXT response
  }
  JOB_LISTINGS {
    INTEGER id PK
    INTEGER company_id FK
    TEXT title
    TEXT status
  }
  ANALYSIS_BOOKMARKS {
    INTEGER id PK
    INTEGER user_id FK
    INTEGER analysis_id FK
  }
```

```mermaid
flowchart LR
  UI[Streamlit UI] --> Service[Auth and database service]
  Service --> Connection[SQLite connection context]
  Connection --> FK[Foreign-key enforcement]
  Connection --> WAL[SQLite WAL journal]
  Connection --> DB[(SQLite database)]
  Service --> Validate[Integrity validation]
  Service --> Backup[Online SQLite backup]
  Backup --> Snapshot[(Validated snapshot)]
  Snapshot --> Restore[Atomic restore]
```

## Connection behavior

Every database operation uses `_connect()`. The context enables foreign keys and busy timeout,
opens the connection, commits successful work, rolls back exceptions, and closes the connection.

Schema initialization is additive and migration-version guarded. WAL and normal synchronous
mode are enabled for concurrent read/write behavior.
