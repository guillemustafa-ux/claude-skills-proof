# Onboarding checklist

The intake form is a JSON object. Field names and rules:

| Field | Required | Valid values |
|---|---|---|
| `legal_name` | yes | non-empty text |
| `contact_name` | yes | non-empty text |
| `contact_email` | yes | an email address |
| `entity_type` | yes | `sole_prop`, `llc`, `s_corp`, `c_corp`, `partnership`, `nonprofit` |
| `ein` | yes, except for `sole_prop` | `NN-NNNNNNN` (nine digits, dash after the second) |
| `fiscal_year_end` | yes | `MM-DD`, a real calendar day |
| `accounting_software` | yes | `quickbooks_online`, `xero`, `other`, `none` |
| `bank_accounts` | yes | whole number, 1 or more |
| `payroll` | yes | `true` or `false` |
| `last_return_filed_year` | yes | a year, not in the future |
| `cash_heavy` | no | `true` or `false` (default `false`) |
| `related_entities` | no | whole number, 0 or more (default 0) |

An empty string or `null` counts as missing.

## Red flags

Each one sends the form to a partner, whatever else is missing:

1. **Behind on filings:** `last_return_filed_year` is more than two years before the current year.
2. **Cash-heavy business:** `cash_heavy` is `true`.
3. **Related entities:** `related_entities` is 2 or more.

## Decision

1. Any red flag: `escalate`.
2. Otherwise, any missing or invalid field: `needs-info`.
3. Otherwise: `ready`.
