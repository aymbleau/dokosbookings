# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import json
from collections import defaultdict
from typing import Any

import frappe
from frappe import _
from frappe.utils import generate_hash, now_datetime, nowdate

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _can_write(doc: Any, user: str | None = None) -> bool:
	"""Return True if *user* may edit *doc* (CreationGuide document or name)."""
	if isinstance(doc, str):
		doc = frappe.get_doc("Bookings Creation Guide", doc)
	return doc.can_write(user or frappe.session.user)


def _is_published_or_authorized(doc: Any, user: str) -> bool:
	if doc.status == "Published":
		return True
	return _can_write(doc, user)


def _stage_to_dict(row: Any) -> dict:
	return {
		"name": row.name,
		"idx": row.idx,
		"title": row.title,
		"description": row.description or "",
		"estimated_duration": row.estimated_duration or 0,
	}


def _step_to_dict(row: Any) -> dict:
	return {
		"name": row.name,
		"idx": row.idx,
		"title": row.title,
		"stage": row.stage or "",
		"stage_idx": row.stage_idx or 0,
		"instructions": row.instructions or "",
		"estimated_duration": row.estimated_duration or 0,
		"tip": row.tip or "",
	}


def _supply_to_dict(row: Any) -> dict:
	return {
		"name": row.name,
		"idx": row.idx,
		"item_name": row.item_name,
		"supply_type": row.supply_type or "Material",
		"quantity": row.quantity or 0,
		"unit": row.unit or "",
		"optional": bool(row.optional),
		"notes": row.notes or "",
		"step": row.step or "",
		"step_idx": row.step_idx or 0,
	}


def _attachment_to_dict(row: Any) -> dict:
	return {
		"name": row.name,
		"idx": row.idx,
		"file_url": row.file_url or "",
		"file_name": row.file_name or "",
		"image_type": row.image_type or "After",
		"step": row.step or "",
		"step_idx": row.step_idx or 0,
	}


def _build_nested_guide(doc: Any) -> list[dict]:
	"""Reassemble the flat child tables into nested stage → step structure."""
	stages = sorted(doc.stages, key=lambda r: r.idx)
	steps = sorted(doc.steps, key=lambda r: (r.stage_idx or 0, r.idx))
	supplies = doc.supplies
	attachments = doc.attachments

	steps_by_stage: dict[str, list] = defaultdict(list)
	for step in steps:
		steps_by_stage[step.stage or ""].append(step)

	supplies_by_step: dict[str, list] = defaultdict(list)
	for s in supplies:
		if s.step:
			supplies_by_step[s.step].append(s)

	attachments_by_step: dict[str, list] = defaultdict(list)
	for a in attachments:
		if a.step:
			attachments_by_step[a.step].append(a)

	nested: list[dict] = []
	for stage in stages:
		stage_dict = _stage_to_dict(stage)
		stage_steps: list[dict] = []
		for step in steps_by_stage.get(stage.name, []):
			step_dict = _step_to_dict(step)
			step_dict["supplies"] = [_supply_to_dict(s) for s in supplies_by_step.get(step.name, [])]
			step_dict["attachments"] = [
				_attachment_to_dict(a) for a in attachments_by_step.get(step.name, [])
			]
			stage_steps.append(step_dict)
		stage_dict["steps"] = stage_steps
		nested.append(stage_dict)

	return nested


def _flatten_and_save(doc: Any, guide_data: dict) -> None:
	"""Explode nested guide_data back into flat child tables and save."""
	doc.title = guide_data.get("title", doc.title)
	# Only allow overriding slug on existing docs (new docs get slug from name via after_insert)
	if doc.name and guide_data.get("slug"):
		doc.slug = guide_data["slug"]
	doc.status = guide_data.get("status", doc.status)
	doc.summary = guide_data.get("summary", doc.summary)
	doc.cover_image = guide_data.get("cover_image", doc.cover_image)
	doc.difficulty = guide_data.get("difficulty", doc.difficulty)
	doc.display_mode = guide_data.get("display_mode", doc.display_mode)
	doc.estimated_duration = guide_data.get("estimated_duration", doc.estimated_duration)
	doc.open_to_community = guide_data.get("open_to_community", doc.open_to_community)

	# Co-editors
	co_editors = guide_data.get("co_editors", None)
	if co_editors is not None:
		doc.set("co_editors", [{"user": e["user"]} for e in co_editors])

	# Resources
	resources = guide_data.get("resources", None)
	if resources is not None:
		doc.set(
			"resources",
			[{"resource": r["resource"], "notes": r.get("notes", "")} for r in resources],
		)

	# Collect existing names to know which ones are new
	existing_stages = {r.name for r in doc.get("stages")}
	existing_steps = {r.name for r in doc.get("steps")}
	existing_supplies = {r.name for r in doc.get("supplies")}
	existing_attachments = {r.name for r in doc.get("attachments")}

	# Flatten stages, steps, supplies, attachments
	doc.set("stages", [])
	doc.set("steps", [])
	doc.set("supplies", [])
	doc.set("attachments", [])

	stage_idx = 0
	for stage_data in guide_data.get("stages", []):
		stage_idx += 1
		# Reuse existing row name if present to preserve progress records
		stage_name = stage_data.get("name") or generate_hash(length=10)
		doc.append(
			"stages",
			{
				"name": stage_name,
				"__islocal": 1 if stage_name not in existing_stages else 0,
				"title": stage_data.get("title", ""),
				"description": stage_data.get("description", ""),
				"estimated_duration": stage_data.get("estimated_duration") or 0,
				"idx": stage_idx,
			},
		)

		step_idx = 0
		for step_data in stage_data.get("steps", []):
			step_idx += 1
			step_name = step_data.get("name") or generate_hash(length=10)
			doc.append(
				"steps",
				{
					"name": step_name,
					"__islocal": 1 if step_name not in existing_steps else 0,
					"title": step_data.get("title", ""),
					"stage": stage_name,
					"stage_idx": stage_idx,
					"instructions": step_data.get("instructions", ""),
					"estimated_duration": step_data.get("estimated_duration") or 0,
					"tip": step_data.get("tip", ""),
					"idx": step_idx,
				},
			)

			for supply_data in step_data.get("supplies", []):
				supply_name = supply_data.get("name") or generate_hash(length=10)
				doc.append(
					"supplies",
					{
						"name": supply_name,
						"__islocal": 1 if supply_name not in existing_supplies else 0,
						"item_name": supply_data.get("item_name", ""),
						"supply_type": supply_data.get("supply_type", "Material"),
						"quantity": supply_data.get("quantity") or 0,
						"unit": supply_data.get("unit", ""),
						"optional": supply_data.get("optional", False),
						"notes": supply_data.get("notes", ""),
						"step": step_name,
						"step_idx": step_idx,
					},
				)

			for att_data in step_data.get("attachments", []):
				att_name = att_data.get("name") or generate_hash(length=10)
				doc.append(
					"attachments",
					{
						"name": att_name,
						"__islocal": 1 if att_name not in existing_attachments else 0,
						"file_url": att_data.get("file_url", ""),
						"file_name": att_data.get("file_name", ""),
						"image_type": att_data.get("image_type", "After"),
						"step": step_name,
						"step_idx": step_idx,
					},
				)

	# Guide-level supplies (no step reference)
	for supply_data in guide_data.get("supplies", []):
		if not supply_data.get("step"):
			supply_name = supply_data.get("name") or generate_hash(length=10)
			doc.append(
				"supplies",
				{
					"name": supply_name,
					"__islocal": 1 if supply_name not in existing_supplies else 0,
					"item_name": supply_data.get("item_name", ""),
					"supply_type": supply_data.get("supply_type", "Material"),
					"quantity": supply_data.get("quantity") or 0,
					"unit": supply_data.get("unit", ""),
					"optional": supply_data.get("optional", False),
					"notes": supply_data.get("notes", ""),
					"step": "",
					"step_idx": 0,
				},
			)

	doc.save()


def _get_progress_for_user(guide_name: str, user: str) -> dict:
	if user == "Guest":
		return {}
	progress_name = frappe.db.get_value(
		"Bookings User Creation Progress",
		{"user": user, "creation_guide": guide_name},
		"name",
	)
	if not progress_name:
		return {"completed_steps": [], "last_active_step": None}
	prog = frappe.get_doc("Bookings User Creation Progress", progress_name)
	return {
		"completed_steps": prog.get_completed_steps(),
		"last_active_step": prog.last_active_step or None,
	}


def _guide_card_dict(doc: Any) -> dict:
	return {
		"name": doc.name,
		"slug": doc.slug,
		"title": doc.title,
		"cover_image": doc.cover_image,
		"summary": doc.summary or "",
		"difficulty": doc.difficulty or "",
		"estimated_duration": doc.estimated_duration or 0,
		"author": doc.author,
		"author_full_name": frappe.db.get_value("User", doc.author, "full_name") if doc.author else "",
		"published_on": str(doc.published_on) if doc.published_on else "",
		"view_count": doc.view_count or 0,
	}


def _get_guide_doc_by_slug(slug: str) -> Any:
	name = frappe.db.get_value("Bookings Creation Guide", {"slug": slug}, "name")
	if not name:
		frappe.throw(_("Bookings Creation Guide not found"), frappe.DoesNotExistError)
	return frappe.get_doc("Bookings Creation Guide", name)


# ---------------------------------------------------------------------------
# Public whitelisted API
# ---------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True, methods=["POST"])
def list_creation_guides(
	difficulty: str | None = None,
	tags: str | None = None,
	duration_min: int | None = None,
	duration_max: int | None = None,
	sort: str = "recent",
	limit: int = 20,
	offset: int = 0,
) -> dict:
	"""Return paginated list of published Bookings Creation Guides."""
	user = frappe.session.user
	filters: list = []
	or_filters: list = [["status", "=", "Published"]]

	if user != "Guest":
		or_filters.append(["author", "=", user])

	if difficulty:
		diff_list = json.loads(difficulty) if isinstance(difficulty, str) else difficulty
		if diff_list:
			filters.append(["difficulty", "in", diff_list])

	if duration_min is not None:
		filters.append(["estimated_duration", ">=", int(duration_min)])
	if duration_max is not None:
		filters.append(["estimated_duration", "<=", int(duration_max)])

	order_map = {
		"recent": "published_on desc",
		"popular": "view_count desc",
		"alpha": "title asc",
	}
	order_by = order_map.get(sort, "published_on desc")

	guides = frappe.get_all(
		"Bookings Creation Guide",
		filters=filters,
		or_filters=or_filters,
		fields=[
			"name",
			"slug",
			"title",
			"cover_image",
			"summary",
			"difficulty",
			"estimated_duration",
			"author",
			"published_on",
			"view_count",
		],
		order_by=order_by,
		limit=int(limit),
		start=int(offset),
	)

	total = len(
		frappe.get_all("Bookings Creation Guide", filters=filters, or_filters=or_filters, pluck="name")
	)

	# Enrich with author full name and tags
	for guide in guides:
		guide["author_full_name"] = (
			frappe.db.get_value("User", guide["author"], "full_name") if guide.get("author") else ""
		)
		guide["tags"] = frappe.get_all(
			"Tag Link",
			filters={"document_type": "Bookings Creation Guide", "document_name": guide["name"]},
			pluck="tag",
		)

	# Filter by tags (OR logic) if requested
	if tags:
		tag_list = json.loads(tags) if isinstance(tags, str) else tags
		if tag_list:
			guides = [g for g in guides if any(t in g["tags"] for t in tag_list)]

	return {"items": guides, "total": total}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def search_creation_guides(query: str, limit: int = 20) -> dict:
	"""Full-text search over Bookings Creation Guide title, summary, and tags."""
	if not query or len(query.strip()) < 2:
		return {"items": [], "total": 0}

	q = f"%{query.strip()}%"
	user = frappe.session.user

	tagged_guides = frappe.get_all(
		"Tag Link",
		filters={"document_type": "Bookings Creation Guide", "tag": ("like", q)},
		pluck="document_name",
	)

	BookingsCreationGuide = frappe.qb.DocType("Bookings Creation Guide")
	q_obj = (
		frappe.qb.from_(BookingsCreationGuide)
		.select(
			BookingsCreationGuide.name,
			BookingsCreationGuide.slug,
			BookingsCreationGuide.title,
			BookingsCreationGuide.cover_image,
			BookingsCreationGuide.summary,
			BookingsCreationGuide.difficulty,
			BookingsCreationGuide.estimated_duration,
			BookingsCreationGuide.author,
			BookingsCreationGuide.published_on,
			BookingsCreationGuide.view_count,
		)
		.limit(int(limit))
	)

	search_cond = (BookingsCreationGuide.title.like(q)) | (BookingsCreationGuide.summary.like(q))
	if tagged_guides:
		search_cond = search_cond | (BookingsCreationGuide.name.isin(tagged_guides))

	q_obj = q_obj.where(search_cond)

	if user != "Guest":
		q_obj = q_obj.where(
			(BookingsCreationGuide.status == "Published") | (BookingsCreationGuide.author == user)
		)
	else:
		q_obj = q_obj.where(BookingsCreationGuide.status == "Published")

	results = q_obj.run(as_dict=True)

	for guide in results:
		guide["author_full_name"] = (
			frappe.db.get_value("User", guide["author"], "full_name") if guide.get("author") else ""
		)
		guide["tags"] = frappe.get_all(
			"Tag Link",
			filters={"document_type": "Bookings Creation Guide", "document_name": guide["name"]},
			pluck="tag",
		)

	return {"items": results, "total": len(results)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def get_guide(slug: str) -> dict:
	"""Return full guide data including nested stages/steps and user progress."""
	doc = _get_guide_doc_by_slug(slug)
	user = frappe.session.user

	if not _is_published_or_authorized(doc, user):
		frappe.throw(_("This guide is not published yet."), frappe.PermissionError)

	# Increment view count without triggering full save
	frappe.db.set_value("Bookings Creation Guide", doc.name, "view_count", (doc.view_count or 0) + 1)

	nested_stages = _build_nested_guide(doc)

	resources = []
	for row in doc.resources:
		resource_doc = frappe.db.get_value(
			"Booking Resource",
			row.resource,
			["name", "label", "route"],
			as_dict=True,
		)
		resources.append(
			{
				"resource": row.resource,
				"label": resource_doc.get("label") or row.resource if resource_doc else row.resource,
				"route": resource_doc.get("route") or "" if resource_doc else "",
				"notes": row.notes or "",
			}
		)

	tags = frappe.get_all(
		"Tag Link",
		filters={"document_type": "Bookings Creation Guide", "document_name": doc.name},
		pluck="tag",
	)

	return {
		"name": doc.name,
		"slug": doc.slug,
		"title": doc.title,
		"status": doc.status,
		"cover_image": doc.cover_image,
		"summary": doc.summary or "",
		"difficulty": doc.difficulty or "",
		"estimated_duration": doc.estimated_duration or 0,
		"display_mode": doc.display_mode or "Stepped Reader",
		"published_on": str(doc.published_on) if doc.published_on else "",
		"author": doc.author,
		"author_full_name": frappe.db.get_value("User", doc.author, "full_name") if doc.author else "",
		"tags": tags,
		"can_write": _can_write(doc, user),
		"open_to_community": bool(doc.open_to_community),
		"stages": nested_stages,
		"supplies": [_supply_to_dict(s) for s in doc.supplies],
		"resources": resources,
		"progress": _get_progress_for_user(doc.name, user),
	}


@frappe.whitelist(methods=["POST"])
def get_guide_for_edit(slug: str | None = None) -> dict:
	"""Return guide data for the editor. Raises PermissionError if not editable."""
	user = frappe.session.user

	if not slug:
		# Scaffold for a new guide
		return {
			"name": "",
			"slug": "",
			"title": "",
			"status": "Draft",
			"cover_image": "",
			"summary": "",
			"difficulty": "",
			"estimated_duration": 0,
			"display_mode": "Stepped Reader",
			"author": user,
			"open_to_community": False,
			"stages": [],
			"supplies": [],
			"resources": [],
			"co_editors": [],
			"tags": [],
			"can_write": True,
		}

	doc = _get_guide_doc_by_slug(slug)

	if not _can_write(doc, user):
		frappe.throw(_("You do not have permission to edit this guide."), frappe.PermissionError)

	nested_stages = _build_nested_guide(doc)
	tags = frappe.get_all(
		"Tag Link",
		filters={"document_type": "Bookings Creation Guide", "document_name": doc.name},
		pluck="tag",
	)

	return {
		"name": doc.name,
		"slug": doc.slug,
		"title": doc.title,
		"status": doc.status,
		"cover_image": doc.cover_image,
		"summary": doc.summary or "",
		"difficulty": doc.difficulty or "",
		"estimated_duration": doc.estimated_duration or 0,
		"display_mode": doc.display_mode or "Stepped Reader",
		"published_on": str(doc.published_on) if doc.published_on else "",
		"author": doc.author,
		"open_to_community": bool(doc.open_to_community),
		"co_editors": [{"user": e.user} for e in doc.co_editors],
		"resources": [{"resource": r.resource, "notes": r.notes or ""} for r in doc.resources],
		"stages": nested_stages,
		"supplies": [_supply_to_dict(s) for s in doc.supplies if not s.step],
		"tags": tags,
		"can_write": True,
	}


@frappe.whitelist(methods=["POST"])
def save_guide(guide_data: str | dict) -> dict:
	"""Create or update a Bookings Creation Guide from nested guide_data."""
	if isinstance(guide_data, str):
		guide_data = json.loads(guide_data)

	user = frappe.session.user
	guide_name = guide_data.get("name")

	if guide_name:
		doc = frappe.get_doc("Bookings Creation Guide", guide_name)
		if not _can_write(doc, user):
			frappe.throw(_("You do not have permission to edit this guide."), frappe.PermissionError)
	else:
		doc = frappe.new_doc("Bookings Creation Guide")
		doc.author = user

	_flatten_and_save(doc, guide_data)

	return {"name": doc.name, "slug": doc.slug}


@frappe.whitelist(methods=["POST"])
def mark_step_done(guide_name: str, step_name: str) -> dict:
	"""Mark a step as done for the current user."""
	user = frappe.session.user
	total_steps = frappe.db.count("Bookings Guide Step", filters={"parent": guide_name})

	progress_name = frappe.db.get_value(
		"Bookings User Creation Progress",
		{"user": user, "creation_guide": guide_name},
		"name",
	)

	if progress_name:
		prog = frappe.get_doc("Bookings User Creation Progress", progress_name)
	else:
		prog = frappe.new_doc("Bookings User Creation Progress")
		prog.user = user
		prog.creation_guide = guide_name

	prog.mark_done(step_name, total_steps)

	return {
		"completed_steps": prog.get_completed_steps(),
		"completed_on": str(prog.completed_on) if prog.completed_on else None,
	}


@frappe.whitelist(methods=["POST"])
def unmark_step_done(guide_name: str, step_name: str) -> dict:
	"""Remove a step from the current user's completed list."""
	user = frappe.session.user
	progress_name = frappe.db.get_value(
		"Bookings User Creation Progress",
		{"user": user, "creation_guide": guide_name},
		"name",
	)

	if not progress_name:
		return {"completed_steps": []}

	prog = frappe.get_doc("Bookings User Creation Progress", progress_name)
	prog.unmark_done(step_name)

	return {"completed_steps": prog.get_completed_steps()}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_progress(guide_name: str) -> dict:
	"""Return the current user's progress for a guide."""
	return _get_progress_for_user(guide_name, frappe.session.user)


@frappe.whitelist(methods=["POST"])
def submit_edit_proposal(
	guide_name: str,
	target_type: str,
	target_name: str,
	proposed_content: str,
) -> dict:
	"""Submit a community edit proposal for a published guide."""
	guide = frappe.get_doc("Bookings Creation Guide", guide_name)

	if not guide.open_to_community:
		frappe.throw(_("This guide is not open to community edits."))

	proposal = frappe.new_doc("Bookings Guide Edit Proposal")
	proposal.creation_guide = guide_name
	proposal.proposed_by = frappe.session.user
	proposal.target_type = target_type
	proposal.target_name = target_name
	proposal.proposed_content = proposed_content
	proposal.status = "Pending"
	proposal.insert(ignore_permissions=True)

	return {"name": proposal.name}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def get_guides_for_resource(resource_name: str) -> list[dict]:
	"""Return published Bookings Creation Guides linked to a given Booking Resource."""
	guide_names = frappe.get_all(
		"Bookings Guide Resource",
		filters={"resource": resource_name},
		pluck="parent",
	)

	if not guide_names:
		return []

	user = frappe.session.user
	filters: list = [["name", "in", guide_names]]
	or_filters: list = [["status", "=", "Published"]]

	if user != "Guest":
		or_filters.append(["author", "=", user])

	guides = frappe.get_all(
		"Bookings Creation Guide",
		filters=filters,
		or_filters=or_filters,
		fields=["name", "slug", "title", "cover_image", "difficulty", "estimated_duration", "author"],
	)

	for guide in guides:
		guide["author_full_name"] = (
			frappe.db.get_value("User", guide["author"], "full_name") if guide.get("author") else ""
		)

	return guides
