"""Re-run migration for sites where the original patch silently did nothing.

The v1 patch (pre_model_sync) had multiple bugs that caused it to exit early
without migrating any data.  This v2 patch runs post_model_sync and uses
the same fixed logic.  The duplicate guard ensures it is a no-op on sites
that were correctly migrated by the fixed v1 patch.
"""

from bookings.patches.migrate_booking_credit_allocation_rules import execute
