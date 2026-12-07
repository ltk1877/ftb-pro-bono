# Accuracy feedback and tracking

## Two separate measures

1. **Measured accuracy:** each saved forecast compared with the published figure once it exists
   (`app/report.py`). Compared against a "no-change" guess (repeat the last published value), so FTB can see
   whether the model adds anything. Expected scoring dates: 2025 in spring or summer 2027, 2026 about mid-2028,
   2027 about mid-2029. The 2026 edition (2024 data) came out July 28, 2026. It is reported as the last one built on
   USDA survey data, so later figures may use a different method: check this before comparing them with the forecast.
2. **Staff feedback:** "reality was about 4% higher than the 2027 forecast". A signal, not ground truth. It is
   shown on the trend chart and listed in the report, and never changes the model or the numbers on screen.

The percentage is relative to the forecast: 4% higher than a 15.0% rate means 15.6%, not 19%. The form shows the
implied rate before saving.

## Storage

`feedback/feedback.csv`, one row per entry: id, time, name, model run, level, area id and name, forecast year,
forecast rate shown, percent difference, implied rate, confidence, basis, note, status. "Withdraw" keeps the row and
sets `status` to `Withdrawn`. Notes must not contain client details.

Opened as a plain file (no server), the page keeps entries in the browser until downloaded; drop the downloaded file
into `feedback/` and it is merged by id.

## Limits

- `serve.py` is for one computer: no login, name is typed by hand. A shared version needs hosting and sign-in
  (undecided).
- Back up `feedback/`; it is not in git.
