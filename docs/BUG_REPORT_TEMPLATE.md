# Bug report template

Copy this into a GitHub issue or a Jira ticket. One bug per report. The example
below is illustrative: it shows the level of detail to write, it is not a defect
that exists in this project.

**Title:** short, specific, says what is wrong and where.
Example: `POST /customers accepts an email address with no domain`

| Field | Value |
|---|---|
| Severity | Critical / High / Medium / Low |
| Priority | P1 / P2 / P3 |
| Environment | API version, Python version, database, OS |
| Found in | test name or build |

**Steps to reproduce**
1. Send `POST /customers` with `{"name": "Asha", "email": "asha@host"}`
2. Query the database: `SELECT email FROM customers WHERE name = 'Asha'`

**Expected result**
HTTP 422 with an error on the `email` field, and no row in `customers`.

**Actual result**
HTTP 201, and the query returns `asha@host`.

**Evidence**
Request and response bodies, the SQL query and its output, the failing test
name, a log excerpt.

**Notes**
Frequency (always, intermittent), workaround, related tickets.

---

## Severity guide

| Severity | Meaning | Example here |
|---|---|---|
| Critical | data loss or wrong money, no workaround | order total ignores quantity |
| High | a core feature breaks | cancelling does not return stock |
| Medium | wrong behaviour with a workaround | list returns items in reverse order |
| Low | cosmetic or very unlikely | error message wording |
