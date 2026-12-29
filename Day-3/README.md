# Week 3 Day 3 — n8n ETL Pipeline for Student Data

An automated **ETL (Extract, Transform, Load)** workflow built in **n8n** that pulls a messy student enrollment CSV from **Google Drive**, cleans and deduplicates the records, filters for active enrollments, and uploads a clean CSV back to Google Drive in one click.

---

## Flow Diagram

```mermaid
flowchart LR
    A[Manual Trigger] --> B[Google Drive: Download<br/>students.csv]
    B --> C[Extract from File<br/>CSV with Header Row]
    C --> D[Code Node:<br/>Trim & Standardize Case]
    D --> E[Remove Duplicates<br/>Key: email + course]
    E --> F[Filter Node:<br/>status == enrolled]
    F --> G[Convert to File:<br/>students_clean.csv]
    G --> H[Google Drive: Upload<br/>students_clean.csv]

    style A fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style B fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style C fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style D fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style E fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style F fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style G fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px
    style H fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px
```

---

## ETL Breakdown

| Stage | n8n Node(s) | What It Does |
| :--- | :--- | :--- |
| **Extract** | `Manual Trigger` → `Google Drive - Download` → `Extract from File` | Downloads `students.csv` from Google Drive and parses each row into an n8n item using the header row. |
| **Transform** | `Clean Data (Code)` → `Remove Duplicates` | Trims extra whitespace, converts `name` and `course` to Title Case, lowercases `email` and `status`, and drops duplicate entries matching the same `email` + `course`. |
| **Filter** | `Filter - Enrolled Only` | Keeps only rows where `status` equals `enrolled`. |
| **Load** | `Convert to File` → `Google Drive - Upload` | Converts the cleaned items back into a CSV named `students_clean.csv` and uploads it to the same Google Drive folder. |

---

## Transformation & Filter Rules

* **Whitespace & Casing:**
  * `name` → Trimmed, extra internal spaces collapsed, formatted in **Title Case**.
  * `email` → Trimmed and converted to **lowercase**.
  * `course` → Trimmed and formatted in **Title Case**.
  * `status` → Trimmed and converted to **lowercase**.
  * `enrolled_date` → Trimmed.
* **Duplicate Definition:** Two rows are treated as duplicates when they share the same normalized **`email` + `course`**.
* **Filter Rule:** Keep only rows where **`status == "enrolled"`**. Rows marked `dropped` or `pending` are excluded from the final output.

---

## Results Summary

| Metric | Row Count |
| :--- | :---: |
| **Input (`students.csv`)** | **18** |
| Duplicates removed (`email` + `course`) | -3 |
| Filtered out (`status != enrolled`) | -2 |
| **Output (`students_clean.csv`)** | **13** |

---

## Repository Contents

* `Week3_Day3_n8n_ETL_Pipeline.json` — Exported n8n workflow file ready to import.
* `students.csv` — Raw messy input dataset (18 rows).
* `students_clean.csv` — Cleaned and filtered output dataset (13 rows).
* `students_input.xlsx` — Excel workbook version with highlighted duplicates/filtered rows and an `ETL_Summary` tab.

---

## How to Run

1. Upload `students.csv` to a folder in your **Google Drive**.
2. Open **n8n** and import `Week3_Day3_n8n_ETL_Pipeline.json`.
3. Open **Google Drive - Download**, connect your **Google Drive OAuth2** credential, and select `students.csv` from the list.
4. Open **Google Drive - Upload**, connect the same credential, and choose your destination folder.
5. Click **Execute workflow** to run the pipeline end-to-end and generate `students_clean.csv` in Google Drive.