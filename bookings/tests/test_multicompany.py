from contextlib import contextmanager

import frappe
from frappe.auth import CookieManager
from bookings.tests.utils import BookingsTestSuite
from webshop.webshop.doctype.override_doctype.booking_settings import (
	MULTICOMPANY_COOKIE_NAME,
	MULTICOMPANY_FLAG_NAME,
)
from webshop.webshop.doctype.website_item.website_item import make_website_item
from webshop.webshop.shopping_cart.cart import (
	_get_cart_quotation,
	get_debtors_account,
	get_shopping_cart_settings,
	update_cart,
)

EXTRA_TEST_RECORD_DEPENDENCIES = ["Company", "Item", "Price List", "User", "Customer Group"]

@contextmanager
def with_cookies(cookies):
	"""Context manager to set cookies in the request"""
	from types import SimpleNamespace

	original_object = frappe.local.cookie_manager if hasattr(frappe.local, "cookie_manager") else None
	original_request = frappe.request
	original_flag = frappe.flags.get(MULTICOMPANY_FLAG_NAME, 0)

	frappe.local.cookie_manager = CookieManager()
	frappe.request = SimpleNamespace(cookies=cookies)
	frappe.flags.pop(MULTICOMPANY_FLAG_NAME, None)  # reset cache so it re-reads from cookies
	for key, value in cookies.items():
		frappe.local.cookie_manager.set_cookie(key, value, expires=365)

	yield

	frappe.local.cookie_manager = original_object
	frappe.request = original_request
	if original_flag != 0:
		frappe.flags[MULTICOMPANY_FLAG_NAME] = original_flag
	else:
		frappe.flags.pop(MULTICOMPANY_FLAG_NAME, None)


@contextmanager
def with_user(user):
	"""Context manager to set user in the request"""
	original_user = frappe.session.user if frappe.session else None
	frappe.set_user(user)
	yield
	frappe.set_user(original_user)


# References to mock data (only INR currency)

DEFAULT_COMPANY = "_Test Company with perpetual inventory"
DEFAULT_PRICE_LIST = "_Test Price List India"
OVERRIDDEN_PRICE_LIST = "_Test Price List India"

ALT_COMPANY_1 = "_Test Company"
ALT_PRICE_LIST_1 = "_Test Price List"

ALT_COMPANY_2 = "_Test Company 3"
ALT_PRICE_LIST_2 = "_Test Price List 2"

TEST_ITEM_1 = {
	"item_code": "_Test MC Item 1",
	"only_companies": [DEFAULT_COMPANY, ALT_COMPANY_1],
}
TEST_ITEM_2 = {
	"item_code": "_Test MC Item 2",
	"only_companies": [DEFAULT_COMPANY, ALT_COMPANY_2],
}
TEST_ITEM_ALL = {
	"item_code": "_Test MC Item All",
	"only_companies": [DEFAULT_COMPANY, ALT_COMPANY_1, ALT_COMPANY_2],
}

TEST_USER = "test@example.com"


class BaseTestBookingCartSettings(BookingsTestSuite):
	def setUp(self) -> None:
		super().setUp()  # note: call super first for rollback to work
		frappe.set_user("Administrator")

		webshop_settings = frappe.get_single("Webshop Settings")
		webshop_settings.update(
			{
				"enabled": 1,
				"company": DEFAULT_COMPANY,
				"price_list": DEFAULT_PRICE_LIST,
				"default_customer_group": "_Test Customer Group",
				"enable_checkout": 1,
				"no_payment_gateway": 1,
			}
		)
		webshop_settings.save()

		booking_settings = frappe.get_single("Booking Settings")
		booking_settings.enable_multi_companies = True

		# NOTE: The overrides are cached for the full runtime.
		booking_settings.cart_settings_overrides = []  # do not forget to clear the list
		booking_settings.append(
			"cart_settings_overrides",
			{
				"company": DEFAULT_COMPANY,
				"price_list": OVERRIDDEN_PRICE_LIST,  # override the default price list
			},
		)
		booking_settings.append(
			"cart_settings_overrides",
			{
				"company": ALT_COMPANY_1,
				"price_list": ALT_PRICE_LIST_1,
			},
		)
		booking_settings.append(
			"cart_settings_overrides",
			{
				"company": ALT_COMPANY_2,
				"price_list": ALT_PRICE_LIST_2,
			},
		)

		booking_settings.save()

		if MULTICOMPANY_FLAG_NAME in frappe.flags:
			del frappe.flags[MULTICOMPANY_FLAG_NAME]  # reset the flag
		frappe.local.cookie_manager = CookieManager()

	def tearDown(self) -> None:
		frappe.clear_cache(doctype="Webshop Settings")
		frappe.clear_cache(doctype="Booking Settings")
		super().tearDown()


class TestBookingCartSettings(BaseTestBookingCartSettings):
	def assertShoppingCartSettings(self, expected: dict):
		actual = get_shopping_cart_settings()
		for key, value in expected.items():
			self.assertEqual(actual.get(key), value)

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": False})
	@with_cookies({})  # no cookie
	def test_no_override_if_disabled(self):
		self.assertShoppingCartSettings({"price_list": DEFAULT_PRICE_LIST})

	@BookingsTestSuite.change_settings("Booking Settings", {"enable_multi_companies": False})
	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_1})
	def test_no_override_if_disabled_even_with_cookie(self):
		self.assertShoppingCartSettings({"price_list": DEFAULT_PRICE_LIST})

	@with_cookies({})  # no cookie
	def test_no_override_if_enabled_even_without_cookie(self):
		self.assertShoppingCartSettings({"price_list": DEFAULT_PRICE_LIST})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_1})
	def test_override_if_cookie1(self):
		self.assertShoppingCartSettings({"price_list": ALT_PRICE_LIST_1})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_2})
	def test_override_if_cookie2(self):
		self.assertShoppingCartSettings({"price_list": ALT_PRICE_LIST_2})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: DEFAULT_COMPANY})
	def test_override_even_if_same_name_as_default_company(self):
		self.assertShoppingCartSettings({"price_list": OVERRIDDEN_PRICE_LIST})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: "Non Existent Company"})
	def test_no_override_if_cookie_is_invalid(self):
		self.assertShoppingCartSettings({"price_list": DEFAULT_PRICE_LIST})

	@with_cookies({})  # no cookie
	def test_company_must_be_none_if_no_cookie(self):
		booking_settings = frappe.get_cached_doc("Booking Settings")
		company = booking_settings.multicompany_get_current_company()
		self.assertIsNone(company)


class TestMulticompanyShoppingCartQuotation(BaseTestBookingCartSettings):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		create_multicompany_test_data()
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		# Delete any quotations linked to test items first
		frappe.db.sql("DELETE FROM `tabQuotation Item` WHERE item_code IN (%s, %s, %s)", 
			(TEST_ITEM_1["item_code"], TEST_ITEM_2["item_code"], TEST_ITEM_ALL["item_code"]))
		
		# Clean up data created for this test to ensure isolation
		for item in [TEST_ITEM_1["item_code"], TEST_ITEM_2["item_code"], TEST_ITEM_ALL["item_code"]]:
			if frappe.db.exists("Website Item", {"item_code": item}):
				frappe.delete_doc("Website Item", frappe.db.get_value("Website Item", {"item_code": item}))
			if frappe.db.exists("Item", item):
				frappe.delete_doc("Item", item)
		
		companies = ["_Test Company with perpetual inventory", "_Test Company", "_Test Company 3"]
		for company in companies:
			acc = frappe.db.get_value("Account", {"account_name": "_TEST Account Parent for Debtors", "company": company})
			if acc:
				frappe.delete_doc("Account", acc)
		
		frappe.db.commit()
		super().tearDownClass()

	def setUp(self) -> None:
		super().setUp()

		self.item1 = frappe.get_doc("Website Item", frappe.db.get_value("Website Item", {"item_code": TEST_ITEM_1["item_code"]}))
		self.item2 = frappe.get_doc("Website Item", frappe.db.get_value("Website Item", {"item_code": TEST_ITEM_2["item_code"]}))
		self.item_all_companies = frappe.get_doc("Website Item", frappe.db.get_value("Website Item", {"item_code": TEST_ITEM_ALL["item_code"]}))

	def make_cart(self, items: list):
		"""
		Adds a list Website Item to cart and return the corresponding quotation.
		The quotation is saved, thus validate() is called.
		"""

		if frappe.session.user != TEST_USER:
			raise ValueError("Invalid test: Use @with_user(TEST_USER) to use the make_cart method.")

		frappe.db.sql("DELETE FROM `tabQuotation Item` WHERE parent IN (SELECT name FROM `tabQuotation` WHERE `contact_email`=%s)", TEST_USER)
		frappe.db.sql("DELETE FROM `tabQuotation` WHERE `contact_email`=%s", TEST_USER)

		try:
			debtor = get_debtors_account(get_shopping_cart_settings())
		except frappe.ValidationError:
			# probably a missing parent account
			booking_settings = frappe.get_cached_doc("Booking Settings")
			company = booking_settings.multicompany_get_current_company()
			debtors_account = frappe.get_doc(
				{
					"doctype": "Account",
					"account_type": "Receivable",
					"root_type": "Asset",
					"is_group": 1,
					"account_name": "_TEST Account Parent for Debtors",
					"parent_account": frappe.get_value(
						"Account",
						filters={
							"is_group": 1,
							"account_currency": "INR",
							"company": company,
						},
						fieldname="name",
					),
					"account_currency": "INR",
					"company": company,
				}
			).insert(ignore_permissions=True)
			debtor = get_debtors_account(get_shopping_cart_settings())

		for item in items:
			update_cart(item.item_code, 1)  # save() is called in update_cart(...)
		return _get_cart_quotation()

	def assertQuotationItems(self, quotation, items_code_and_qty: dict):
		items_code_and_qty = {
			(item_code if isinstance(item_code, str) else item_code.item_code): qty
			for item_code, qty in items_code_and_qty.items()
		}
		for q_item in quotation.items:
			if q_item.item_code not in items_code_and_qty:
				print(quotation.as_dict())
				self.fail(f"Unexpected item {q_item.item_code} in quotation.")
			expected_qty = items_code_and_qty[q_item.item_code]
			self.assertAlmostEqual(q_item.qty, expected_qty)
		self.assertEqual(len(quotation.items), len(items_code_and_qty))

	@BookingsTestSuite.change_settings(
		"Booking Settings", {"enable_multi_companies": False}
	)  # call this first because of permissions
	@with_cookies({})  # no cookie
	@with_user(TEST_USER)
	def test_cart_nonregression_if_disabled(self):
		quotation = self.make_cart([self.item1, self.item2])
		self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup
		self.assertEqual(quotation.company, DEFAULT_COMPANY)
		self.assertEqual(quotation.selling_price_list, DEFAULT_PRICE_LIST)
		self.assertQuotationItems(quotation, {self.item1: 1, self.item2: 1})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_1})
	@with_user(TEST_USER)
	def test_cart_exclude_unavailable_items_from_cart1(self):
		# Note: we add self.item_all_companies to the cart to make sure it's not empty.
		quotation = self.make_cart([self.item_all_companies, self.item1, self.item2])
		self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup

		self.assertEqual(quotation.company, ALT_COMPANY_1)
		self.assertEqual(quotation.selling_price_list, ALT_PRICE_LIST_1)
		self.assertQuotationItems(quotation, {self.item_all_companies: 1, self.item1: 1})

	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_2})
	@with_user(TEST_USER)
	def test_cart_exclude_unavailable_items_from_cart2(self):
		# Note: we add self.item_all_companies to the cart to make sure it's not empty.
		quotation = self.make_cart([self.item_all_companies, self.item1, self.item2])
		self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup

		self.assertEqual(quotation.company, ALT_COMPANY_2)
		self.assertEqual(quotation.selling_price_list, ALT_PRICE_LIST_2)
		self.assertQuotationItems(quotation, {self.item_all_companies: 1, self.item2: 1})

	@with_cookies({})  # no cookie
	@with_user(TEST_USER)
	def test_cart_accepts_items_from_default_company_if_no_cookie(self):
		# Here we try to add items to a cart, but none can be added because they can't be sold by the None company.
		# This would ideally raise a MandatoryError for `items`, as no item was added to the cart.
		# But we instead accept those from the default company to avoid changing the
		# behavior of the cart for incorrect use cases of the multi-company feature.
		quotation = self.make_cart([self.item_all_companies, self.item1, self.item2])
		self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup just in case

		self.assertEqual(quotation.company, DEFAULT_COMPANY)
		self.assertEqual(quotation.selling_price_list, DEFAULT_PRICE_LIST)  # tested elsewhere
		self.assertQuotationItems(quotation, {self.item_all_companies: 1, self.item1: 1, self.item2: 1})

	@BookingsTestSuite.change_settings("Webshop Settings", {"company": ALT_COMPANY_1})
	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_2})
	@with_user(TEST_USER)
	def test_cart_exclude_unavailable_items_from_cart_even_if_it_means_making_it_empty(self):
		try:
			# Here we try to add items to a cart, but none can be added because they are not available for the company.
			# This should raise a MandatoryError for `items`, as no item was added to the cart.
			quotation = self.make_cart([self.item1])
			self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup just in case
			print(quotation.as_dict())
			self.fail("Expected a MandatoryError for `items`.")
		except frappe.MandatoryError:
			# 2) A MandatoryError should be raised
			pass  # expected
		except frappe.ValidationError:
			# 3) No other exception should be raised
			raise AssertionError("Expected a MandatoryError for `items`.")

	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_1})
	@with_user(TEST_USER)
	def test_company_must_be_the_same_as_cookie_if_valid(self):
		booking_settings = frappe.get_cached_doc("Booking Settings")
		company = booking_settings.multicompany_get_current_company()
		if company:
			self.assertEqual(company, ALT_COMPANY_1)
		else:
			self.fail("Failed to retrieve the company from cookies.")

	@BookingsTestSuite.change_settings("Webshop Settings", {"company": ALT_COMPANY_2})
	@with_cookies({MULTICOMPANY_COOKIE_NAME: ALT_COMPANY_1})
	@with_user(TEST_USER)
	def test_cart_company_must_be_the_same_as_cookie(self):
		booking_settings = frappe.get_cached_doc("Booking Settings")
		company = booking_settings.multicompany_get_current_company()
		if company:
			self.assertEqual(company, ALT_COMPANY_1)
		else:
			self.fail("Failed to retrieve the company from cookies.")

		quotation = _get_cart_quotation()
		self.addCleanup(quotation.delete, ignore_permissions=True)  # cleanup

		self.assertEqual(quotation.company, company)


def create_multicompany_test_data():
	from webshop.webshop.doctype.website_item.website_item import make_website_item

	items_to_create = [
		TEST_ITEM_1,
		TEST_ITEM_2,
		TEST_ITEM_ALL,
	]

	for item_data in items_to_create:
		item_code = item_data["item_code"]
		only_companies = item_data["only_companies"]

		if not frappe.db.exists("Item", item_code):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": item_code,
				"item_name": item_code,
				"item_group": "Products",
				"is_stock_item": 0,
			}).insert(ignore_permissions=True)

		res = frappe.get_list("Website Item", filters={"item_code": item_code}, limit=1, fields=["name"])
		if res:
			it = frappe.get_doc("Website Item", res[0].name)
			it.only_companies = []
			for c in only_companies:
				it.append("only_companies", {"company": c})
			it.save(ignore_permissions=True)
		else:
			it = make_website_item(frappe.get_doc("Item", item_code), save=False)
			it.only_companies = []
			for c in only_companies:
				it.append("only_companies", {"company": c})
			it.insert(ignore_permissions=True)

	companies = ["_Test Company with perpetual inventory", "_Test Company", "_Test Company 3"]
	for company in companies:
		if not frappe.db.exists("Account", {"account_name": "_TEST Account Parent for Debtors", "company": company}):
			parent = frappe.get_value("Account", filters={"is_group": 1, "account_currency": "INR", "company": company}, fieldname="name")
			if parent:
				try:
					frappe.get_doc({
						"doctype": "Account",
						"account_type": "Receivable",
						"root_type": "Asset",
						"is_group": 1,
						"account_name": "_TEST Account Parent for Debtors",
						"parent_account": parent,
						"account_currency": "INR",
						"company": company,
					}).insert(ignore_permissions=True)
				except frappe.DuplicateEntryError:
					pass

	frappe.db.commit()

	frappe.db.commit()