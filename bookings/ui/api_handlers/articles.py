import frappe
from frappe import _
from frappe.utils import is_markdown, markdown
from frappe.website.doctype.help_article.help_article import get_level_class


@frappe.whitelist(allow_guest=True)
def get_help_articles():

	filters = dict(published=1)

	if frappe.session.user == "Guest":
		filters["login_required"] = 0

	categories = frappe.get_all("Help Category", filters=filters, fields=["name", "category_name", "category_name", "cover_image", "category_description"])

	for category in categories:
		filters["category"] = category.name
		articles = frappe.get_all(
			"Help Article",
			fields=["name", "title", "author", "level", "content"],
			filters=filters,
		)

		for article in articles:
			article["level_class_color"] = get_level_class(article.level)
			article["level"] = _(article.level)

		category["articles"] = articles

	return categories


@frappe.whitelist(allow_guest=True)
def get_help_article(id):
	doc = frappe.get_cached_doc("Help Article", id).as_dict()
	if doc["login_required"] and frappe.session.user == "Guest":
		frappe.throw(_("You need to be logged in to access this page"), frappe.PermissionError)

	if is_markdown(doc["content"]):
		doc["content"] = markdown(doc["content"])

	doc["level_class_color"] = get_level_class(doc.level)
	doc["level"] = _(doc["level"])

	return doc
