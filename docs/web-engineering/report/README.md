# Implementation report

`ModelGuard_Implementation_Report_IEEE.pdf` is the report. It is built from `report_ieee.html`, with its images in `img_ieee/`.

To change it, edit `report_ieee.html` (not the PDF), then print it to PDF from this folder:

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless --no-pdf-header-footer --print-to-pdf="$PWD\ModelGuard_Implementation_Report_IEEE.pdf" "file:///$($PWD -replace '\\','/')/report_ieee.html"
```

Check it is still 4 to 6 pages.

The screenshots come from `frontend/e2e/responsive-a11y.mjs` and `frontend/e2e/flows.mjs` (see `docs/web-engineering/testing.md`).
