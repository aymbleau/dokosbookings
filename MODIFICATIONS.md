# MODIFICATIONS

This repository is an unaltered-history import of Dokos Bookings (dokos/bookings) (GNU AGPL v3) carrying a small number of changes
made for a private Frappe Cloud bench ("Wellness Studio OS"). This file is the visible notice
of modification required by AGPL v3 section 5(a). The licence of the whole work is unchanged (see `license.txt`).

Branch: `v5-frappe-cloud`. Base: upstream commit `2abcc67` (v2.26.1).
Our changes are listed below with their dates; `git diff 2abcc67..v5-frappe-cloud` shows them exactly.
No synchronisation with the upstream repository has been made since the base commit.

| Date | Commit | File | Change |
|---|---|---|---|
| 2026-12-02 | 4a8825b | bookings/bookings/doctype/resource_booking/resource_booking.py | Adds `list_template` to the web list context so that `/bookings` no longer answers HTTP 500 |

The version deployed for Wellness Studio OS is identified by the Git tag `wso-ref-2026-12-02`.
