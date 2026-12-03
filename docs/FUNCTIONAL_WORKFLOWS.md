# ScamLens_AI Functional Workflows

## Authentication

1. The user reaches the public landing page.
2. Sign-in or registration opens the existing authentication panel.
3. Authentication validates email, password, active status, and selected role.
4. A random opaque token is returned and stored in session state.
5. The server stores only the token digest and expiry in SQLite.
6. Every rerun resolves the token and account role.
7. Sign-out revokes the token and clears private session keys.

## Job analysis

1. Candidate or Company selects the job-analysis page.
2. The form validates title and at least one text field.
3. Salary bounds are checked when provided.
4. Text is cleaned and normalized for the text-only model.
5. The cached frozen model produces a calibrated probability.
6. The selected mode applies its validation-selected threshold.
7. The UI separates the prediction from rule-based indicators.
8. The exact result is stored in the authenticated user's history.
9. A identical submission cannot create a duplicate result through the rerun guard.

## Candidate report workflow

1. History queries are scoped to the candidate ID.
2. Search, prediction, date, sort, and pagination use SQL filters.
3. Opening a report requires ownership at service level.
4. Saving and removing bookmarks validate both candidate and analysis ownership.
5. PDF export renders the stored record and does not rerun inference.

## Chatbot workflow

1. Candidate opens Assistant.
2. Suggested questions or chat input select a fixed local intent.
3. Empty messages are ignored.
4. The scripted response is linked to the latest stored session result when relevant.
5. The question and response are persisted only for the Candidate.
6. Clear chat deletes the account's saved exchanges.

## Company workflow

1. Company profile fields are owner-scoped.
2. Job creation validates required fields and salary/deadline/URL values.
3. Idempotency prevents duplicate job submissions.
4. Job editing and status changes include company ownership predicates.
5. Closed jobs cannot be reopened.
6. Analytics use database records and never substitute dummy values.

## Admin workflow

1. Active Admin role is resolved from the database.
2. Aggregation queries use date, role, prediction, and search filters.
3. User search and status changes use confirmed/authorized operations.
4. Private posting fields and password hashes are not displayed.
