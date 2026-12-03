# ScamLens_AI Submission Checklist

## Repository

- [ ] Commit project changes with final documentation.
- [ ] Confirm no `.env`, SQLite database, backup, or private log is tracked.
- [ ] Confirm model artifact and checksum remain in place.
- [ ] Confirm required assets and reports are included.
- [ ] Verify Git LFS only if a processed dataset is distributed.

## Application

- [x] Streamlit entry point starts.
- [x] Three roles route through actual navigation.
- [x] Frozen model loads.
- [x] Prediction history persists.
- [x] Candidate chat persists and can be cleared.
- [x] SQLite integrity is valid.
- [x] English/Hindi behavior is implemented.
- [x] Light/dark theme configuration is present.
- [ ] Target-host browser matrix is complete.

## Demonstration

- [ ] Add final screenshots.
- [ ] Prepare candidate demonstration account.
- [ ] Prepare company demonstration account.
- [ ] Prepare admin account through environment variables only.
- [ ] Confirm no demo admin is enabled.
- [ ] Verify PDF download in a real browser.
- [ ] Prepare a clearly labeled example posting.

## Deployment

- [ ] Docker available and image built.
- [ ] Container health endpoint passes.
- [ ] Persistent SQLite volume passes restart test.
- [ ] HTTPS/TLS terminated through platform/reverse proxy.
- [ ] Real secrets loaded from platform secret manager.
- [ ] External advisory/CVE scan executed.

## Academic documentation

- [x] README and author details are present.
- [x] Architecture and workflow diagrams are present.
- [x] Database schema and backup guides are present.
- [x] Final report placeholder exists.
- [ ] Institution, supervisor, roll number, and certificate signatures are filled.
