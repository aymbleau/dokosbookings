# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

# import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase


# On IntegrationTestCase, the doctype test records and all
# link-field test record dependencies are recursively loaded
# Use these module variables to add/remove to/from that list
EXTRA_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]
IGNORE_TEST_RECORD_DEPENDENCIES = []  # eg. ["User"]


class UnitTestVenueSettings(UnitTestCase):
	"""
	Unit tests for VenueSettings.
	Use this class for testing individual functions and methods.
	"""

	pass


class IntegrationTestVenueSettings(IntegrationTestCase):
	"""
	Integration tests for VenueSettings.
	Use this class for testing interactions between multiple components.
	"""

	pass
