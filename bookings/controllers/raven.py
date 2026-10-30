# Copyright (c) 2026, Dokos SAS and contributors
# For license information, please see license.txt

"""Open the Raven chat app to portal members.

Raven is built for desk users: its "Raven User" role is created with desk access, so giving it
to a Website User turns them into a System User. When `Booking Settings.raven_enabled` is set,
this module:

- removes desk access from the "Raven User" role, so members stay Website Users;
- gives the role to every Website User who has `Booking Settings.raven_member_role`;
- adds those members to one private community workspace (`Booking Settings.raven_workspace`);
- keeps members out of the other workspaces and their channels, where Raven checks permissions.

Raven reads its user directory, online presence and workspace list without permission checks,
so members still see every Raven user and every Public workspace. The settings form says so.
"""

import frappe
from frappe import _

RAVEN_ROLE = "Raven User"
MIN_RAVEN_MAJOR_VERSION = 3
DEFAULT_CHANNEL = "general"


def get_raven_status() -> tuple[str, str | None]:
	"""Return ("ok" | "not_installed" | "too_old", installed version)."""
	if "raven" not in frappe.get_installed_apps():
		return "not_installed", None

	version = get_raven_version()
	if not is_supported_version(version):
		return "too_old", version

	return "ok", version


def get_raven_version() -> str | None:
	try:
		import raven

		return raven.__version__
	except (ImportError, AttributeError):
		return None


def is_supported_version(version: str | None) -> bool:
	"""Raven 3 or later. Development builds without a version are refused."""
	try:
		return int((version or "").split(".")[0]) >= MIN_RAVEN_MAJOR_VERSION
	except ValueError:
		return False


def raven_available() -> bool:
	return get_raven_status()[0] == "ok"


def get_raven_status_message(status: str, version: str | None) -> str:
	if status == "too_old":
		return _("Raven {0} is installed; version {1} or later is required.").format(
			version, MIN_RAVEN_MAJOR_VERSION
		)
	return _(
		"Install the Raven app (version {0} or later) on this site first to open the chat to portal members."
	).format(MIN_RAVEN_MAJOR_VERSION)


def get_settings() -> frappe._dict:
	settings = frappe.get_cached_doc("Booking Settings")
	return frappe._dict(
		enabled=settings.get("raven_enabled"),
		member_role=settings.get("raven_member_role"),
		workspace=settings.get("raven_workspace"),
	)


def is_active() -> bool:
	"""The option is on and a supported Raven is installed."""
	settings = get_settings()
	return bool(settings.enabled and settings.workspace and raven_available())


def is_website_user(user: str) -> bool:
	if user in ("Guest", "Administrator"):
		return False
	return frappe.get_cached_value("User", user, "user_type") == "Website User"


# Settings


def validate_settings(settings) -> None:
	"""Called from Booking Settings.validate."""
	if not settings.get("raven_enabled"):
		return

	status, version = get_raven_status()
	if status != "ok":
		frappe.throw(get_raven_status_message(status, version))

	validate_workspace(settings.get("raven_workspace"))
	add_portal_link(settings)


def validate_workspace(workspace: str) -> None:
	workspace_type = frappe.db.get_value("Raven Workspace", workspace, "type")
	if workspace_type == "Public":
		frappe.throw(
			_(
				"The Raven workspace {0} is Public: every Raven user can see and join it. Choose a Private workspace for portal members."
			).format(frappe.bold(workspace))
		)

	# Raven makes the creator the workspace admin, so the creator must be a Raven user.
	if not workspace_type and not frappe.db.exists("Raven User", {"user": frappe.session.user, "enabled": 1}):
		frappe.throw(
			_(
				"Only a Raven user can create the workspace {0}. Create it in Raven first, or save these settings as a Raven user."
			).format(frappe.bold(workspace))
		)


def add_portal_link(settings) -> None:
	"""Show a "Chat" entry in the portal sidebar for members."""
	if any((row.url or "").rstrip("/") == "/raven" for row in settings.links):
		return

	settings.append(
		"links",
		{
			"label": _("Chat"),
			"url": "/raven",
			"icon": "message-circle",
			"limit_to_role": settings.get("raven_member_role"),
		},
	)


def configure(settings) -> None:
	"""Called from Booking Settings.on_update when the Raven fields changed."""
	if not settings.get("raven_enabled"):
		return

	remove_desk_access_from_raven_role()
	ensure_workspace(settings.raven_workspace)
	warn_about_public_workspaces(settings.raven_workspace)
	frappe.enqueue(sync_all_members, queue="long", enqueue_after_commit=True)


def remove_desk_access_from_raven_role() -> None:
	"""Members must stay Website Users.

	The role is not saved: Role.on_update would re-type every holder at once, and staff whose
	only desk role is "Raven User" would lose the desk. They are listed instead.
	"""
	if not frappe.db.get_value("Role", RAVEN_ROLE, "desk_access"):
		return

	frappe.db.set_value("Role", RAVEN_ROLE, "desk_access", 0)

	staff = get_staff_relying_on_raven_role()
	if staff:
		frappe.msgprint(
			_(
				"These users only have the {0} role as a desk role. Give them another desk role, or they will lose access to the desk the next time their user is saved: {1}"
			).format(frappe.bold(RAVEN_ROLE), ", ".join(staff)),
			title=_("Check staff roles"),
			indicator="orange",
		)


def get_staff_relying_on_raven_role() -> list[str]:
	desk_roles = set(frappe.get_all("Role", filters={"desk_access": 1}, pluck="name"))
	raven_staff = frappe.get_all(
		"Has Role",
		filters={"role": RAVEN_ROLE, "parenttype": "User"},
		pluck="parent",
	)
	staff = []
	for user in set(raven_staff):
		if frappe.get_cached_value("User", user, "user_type") != "System User":
			continue
		if not desk_roles.intersection(frappe.get_roles(user)):
			staff.append(user)
	return sorted(staff)


def ensure_workspace(workspace: str) -> None:
	"""Create the private community workspace and its first channel."""
	if frappe.db.exists("Raven Workspace", workspace):
		return

	# The creator becomes the workspace admin (see validate_workspace).
	frappe.get_doc(
		{
			"doctype": "Raven Workspace",
			"workspace_name": workspace,
			"type": "Private",
			"can_only_join_via_invite": 1,
			"only_admins_can_create_channels": 1,
		}
	).insert(ignore_permissions=True)

	frappe.get_doc(
		{
			"doctype": "Raven Channel",
			"channel_name": DEFAULT_CHANNEL,
			"type": "Open",
			"workspace": workspace,
		}
	).insert(ignore_permissions=True)


def warn_about_public_workspaces(workspace: str) -> None:
	public = frappe.get_all(
		"Raven Workspace",
		filters={"type": "Public", "name": ("!=", workspace)},
		pluck="name",
	)
	if public:
		frappe.msgprint(
			_(
				"Portal members can see and join Public Raven workspaces. Make these workspaces Private if they are for your team only: {0}"
			).format(", ".join(public)),
			title=_("Public Raven workspaces"),
			indicator="orange",
		)


def sync_all_members() -> None:
	"""Give Raven access to every enabled Website User who has the member role."""
	if not is_active():
		return

	users = frappe.get_all(
		"User",
		filters={
			"user_type": "Website User",
			"enabled": 1,
			"name": ("in", get_users_with_role(get_settings().member_role)),
		},
		pluck="name",
	)
	for user in users:
		if RAVEN_ROLE in frappe.get_roles(user):
			ensure_workspace_member(user)
		else:
			# Saving the user goes through on_user_validate and Raven's own User hooks.
			frappe.get_doc("User", user).save(ignore_permissions=True)


def get_users_with_role(role: str) -> list[str]:
	return frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")


# Document events


def on_user_validate(doc, method=None) -> None:
	"""User.validate: give the "Raven User" role to members.

	Raven's own User hooks then create the Raven User record, which triggers
	on_raven_user_update.
	"""
	if not doc.enabled or doc.user_type != "Website User":
		return
	if not is_active():
		return

	roles = {row.role for row in doc.get("roles")}
	if get_settings().member_role in roles and RAVEN_ROLE not in roles:
		doc.append("roles", {"role": RAVEN_ROLE})


def on_raven_user_update(doc, method=None) -> None:
	"""Raven User after_insert / on_update: put members in the community workspace."""
	if not doc.enabled or doc.get("type") == "Bot" or not doc.user:
		return
	if not is_website_user(doc.user) or not is_active():
		return

	ensure_workspace_member(doc.user)


def ensure_workspace_member(user: str) -> None:
	workspace = get_settings().workspace
	if not frappe.db.exists("Raven Workspace", workspace):
		return
	if frappe.db.exists("Raven Workspace Member", {"workspace": workspace, "user": user}):
		return

	frappe.get_doc({"doctype": "Raven Workspace Member", "workspace": workspace, "user": user}).insert(
		ignore_permissions=True
	)


# Permissions
#
# A has_permission hook can only deny, and anything falsy denies: return True when the rule
# does not apply.


def _restricts(user: str | None) -> str | None:
	"""The community workspace when `user` is a member to restrict, else None."""
	user = user or frappe.session.user
	if not is_website_user(user) or not is_active():
		return None
	return get_settings().workspace


def workspace_has_permission(doc, ptype=None, user=None) -> bool:
	workspace = _restricts(user)
	return not workspace or doc.name == workspace


def workspace_member_has_permission(doc, ptype=None, user=None) -> bool:
	workspace = _restricts(user)
	if not workspace or ptype == "read":
		return True
	return doc.workspace == workspace


def channel_has_permission(doc, ptype=None, user=None) -> bool:
	workspace = _restricts(user)
	# Direct messages have no workspace.
	if not workspace or not doc.get("workspace"):
		return True
	return doc.workspace == workspace


def raven_user_query_conditions(user=None) -> str:
	"""Members only list the users of their workspace (and bots)."""
	workspace = _restricts(user)
	if not workspace:
		return ""
	members = (
		f"select `user` from `tabRaven Workspace Member` where `workspace` = {frappe.db.escape(workspace)}"
	)
	return f"(`tabRaven User`.`type` = 'Bot' or `tabRaven User`.`name` in ({members}))"
