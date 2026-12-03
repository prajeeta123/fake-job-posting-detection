# ScamLens_AI Demonstration Script

## 1. Introduction

Introduce ScamLens_AI as a local, Streamlit-based academic job-posting review system.
Explain that it provides an estimated risk score and warning indicators; it does not verify
an employer or prove that a posting is fraudulent.

## 2. Landing page

Show the public landing page, navigation, and language/theme controls.

## 3. Candidate workflow

1. Register or sign in as a Candidate.
2. Open Analyze Job.
3. Use clearly labeled demonstration text. State that demonstration text is not real evidence.
4. Analyze the posting and explain the probability, threshold, prediction label, and separate indicators.
5. Open My Analysis History.
6. Search or filter the stored result.
7. Open the stored report, bookmark it, and download the PDF.
8. Demonstrate Saved Reports.
9. Open the scripted Assistant and ask a fixed job-safety question.

## 4. Company workflow

1. Sign out and sign in as a Company.
2. Open Company Profile and show existing profile fields.
3. Open Post a Job and create a clearly labeled demonstration listing.
4. Open Manage Jobs, edit or activate the listing, and show status controls.
5. Open Job Analytics and explain that values come from database rows.
6. Explain that application tracking is unavailable in the current implementation.

## 5. Admin workflow

1. Sign out and sign in as the configured Admin.
2. Show real database summary metrics and recent activity.
3. Open User Management and demonstrate search/filter or account-status controls.

## 6. Architecture and limitations

Explain Streamlit routing, SQLite persistence, authentication, role checks, the frozen model,
PDF generation, and the absence of external AI or application-tracking services.
End with the data-isolation and model-estimate limitations.
