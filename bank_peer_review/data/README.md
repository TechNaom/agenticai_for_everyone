# Data Directory

Downloaded SEC filings are stored locally under `data/raw/`.

`data/raw/` is intentionally not committed because filing HTML files are large
and can be regenerated from public SEC EDGAR sources.

Use the ingestion/download scripts to rebuild local filing samples when needed.
