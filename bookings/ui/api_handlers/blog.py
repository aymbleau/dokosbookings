import frappe
from frappe.website.doctype.blog_post.blog_post import BlogPost, get_blog_list


@frappe.whitelist(allow_guest=True)
def list_blog_posts():
	return get_blog_list("Blog Post")


@frappe.whitelist(allow_guest=True)
def get_blog_post(id: str):
	doc: "BlogPost" = frappe.get_doc("Blog Post", {"route": id})  # type: ignore
	ctx = frappe._dict(doc=doc)
	doc.get_context(ctx)
	return {
		"title": doc.title,
		"content": ctx.content,
		"intro": ctx.blog_intro,
		"image": doc.meta_image,
	}
