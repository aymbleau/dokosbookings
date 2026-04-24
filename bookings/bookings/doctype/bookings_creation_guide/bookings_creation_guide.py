# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

import re
import unicodedata
from typing import TYPE_CHECKING

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate

if TYPE_CHECKING:
	from frappe.types import DF


def _slugify(value: str) -> str:
	"""Convert *value* to a URL-safe lowercase slug."""
	value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
	value = re.sub(r"[^\w\s-]", "", value).strip().lower()
	return re.sub(r"[-\s]+", "-", value)


class BookingsCreationGuide(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from bookings.bookings.doctype.bookings_creation_guide_tags.bookings_creation_guide_tags import BookingsCreationGuideTags
		from bookings.bookings.doctype.bookings_guide_attachment.bookings_guide_attachment import BookingsGuideAttachment
		from bookings.bookings.doctype.bookings_guide_editor.bookings_guide_editor import BookingsGuideEditor
		from bookings.bookings.doctype.bookings_guide_resource.bookings_guide_resource import BookingsGuideResource
		from bookings.bookings.doctype.bookings_guide_stage.bookings_guide_stage import BookingsGuideStage
		from bookings.bookings.doctype.bookings_guide_step.bookings_guide_step import BookingsGuideStep
		from bookings.bookings.doctype.bookings_guide_supply.bookings_guide_supply import BookingsGuideSupply
		from frappe.types import DF

		attachments: DF.Table[BookingsGuideAttachment]
		author: DF.Link | None
		co_editors: DF.Table[BookingsGuideEditor]
		cover_image: DF.AttachImage | None
		difficulty: DF.Literal["", "Beginner", "Intermediate", "Advanced"]
		display_mode: DF.Literal["Stepped Reader", "Slideshow", "Printable"]
		estimated_duration: DF.Duration | None
		naming_series: DF.Literal["GUIDE-.####"]
		open_to_community: DF.Check
		published_on: DF.Date | None
		resources: DF.Table[BookingsGuideResource]
		slug: DF.Data | None
		stages: DF.Table[BookingsGuideStage]
		status: DF.Literal["Draft", "Published", "Archived"]
		steps: DF.Table[BookingsGuideStep]
		summary: DF.SmallText | None
		supplies: DF.Table[BookingsGuideSupply]
		tags: DF.TableMultiSelect[BookingsCreationGuideTags]
		title: DF.Data
		view_count: DF.Int
	# end: auto-generated types

	def before_insert(self) -> None:
		self._set_author()

	def after_insert(self) -> None:
		# Name is available after insert — derive slug from it
		self._ensure_slug_from_title()
		self.db_set("slug", self.slug)

	def before_save(self) -> None:
		if not self.slug and self.name:
			self._ensure_slug_from_title()
		if self.status == "Published" and not self.published_on:
			self.published_on = nowdate()

	def validate(self) -> None:
		if self.status == "Published":
			self._validate_publishable()

	def _ensure_slug_from_title(self) -> None:
		"""Set slug from the title (e.g. Test Guide → test-guide). Appends a unique suffix if needed."""
		if self.title and not self.slug:
			base_slug = _slugify(self.title)
			exists = frappe.db.exists("Bookings Creation Guide", {"slug": ("like", f"{base_slug}%")})
			if exists and exists != self.name:
				# Check exact
				exact_exists = frappe.db.exists("Bookings Creation Guide", {"slug": base_slug})
				if exact_exists and exact_exists != self.name:
					self.slug = f"{base_slug}-{self.name.lower()}"
				else:
					self.slug = base_slug
			else:
				self.slug = base_slug

	def _set_author(self) -> None:
		if not self.author:
			self.author = frappe.session.user

	def _validate_publishable(self) -> None:
		# Uncomment if needed
		# if not self.summary:
		# 	frappe.throw(_("Please add a summary before publishing."))
		# if not self.stages:
		# 	frappe.throw(_("Please add at least one stage before publishing."))
		# if not self.steps:
		# 	frappe.throw(_("Please add at least one step before publishing."))
		return

	def can_write(self, user: str | None = None) -> bool:
		"""Return True if *user* (defaults to session user) may edit this guide."""
		user = user or frappe.session.user
		if user == "Guest":
			return False
		if set(frappe.get_roles(user)) & {"System Manager", "Fablab Manager"}:
			return True
		if self.author == user:
			return True
		return any(row.user == user for row in self.co_editors)
