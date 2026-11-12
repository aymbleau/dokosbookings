from bookings.bookings.doctype.resource_booking.resource_booking import remove_booked_slot
from bookings.bookings.shopping_cart.cart import (
	apply_coupon_code,
	place_order,
	remove_coupon_code,
	update_cart,
	update_cart_address,
)
from bookings.ui.api_handlers.account import get_contact_details, set_contact_details
from bookings.ui.api_handlers.articles import get_help_article, get_help_articles
from bookings.ui.api_handlers.blog import get_blog_post, list_blog_posts
from bookings.ui.api_handlers.book import book_new_slot
from bookings.ui.api_handlers.booking import (
	get_availabilities_for_cart,
	get_booking,
	get_events_for_portal_calendar,
	get_resources,
	list_bookings,
)
from bookings.ui.api_handlers.contract import get_contract, sign_contract
from bookings.ui.api_handlers.creation_guide import (
	approve_guide_suggestion,
	delete_guide,
	get_guide,
	get_guide_for_edit,
	get_guide_history,
	get_guide_suggestions,
	get_guides_for_resource,
	get_progress,
	list_creation_guides,
	mark_step_done,
	reject_guide_suggestion,
	save_guide,
	search_creation_guides,
	submit_edit_proposal,
	toggle_favorite,
	unmark_step_done,
)
from bookings.ui.api_handlers.credit import get_credit_balance, get_credit_types
from bookings.ui.api_handlers.customer import get_customer_details, get_customers, set_customer_details
from bookings.ui.api_handlers.documents import create_document, get_document
from bookings.ui.api_handlers.event import download_ical, get_event, list_events
from bookings.ui.api_handlers.event_registration import (
	get_event_registration_form,
	list_event_registrations,
	register_to_event,
)
from bookings.ui.api_handlers.file import upload_file
from bookings.ui.api_handlers.issue import (
	create_issue,
	get_comments_list,
	get_issue_details,
	get_ticket_details,
)
from bookings.ui.api_handlers.list import get_list
from bookings.ui.api_handlers.members import (
	get_my_permissions,
	list_org_members,
	list_permission_specs,
	upsert_org_members,
)
from bookings.ui.api_handlers.orgs import get_my_customers
from bookings.ui.api_handlers.payment import delete_payment_method, get_payment_url, list_payment_methods
from bookings.ui.api_handlers.resource import get_resource, get_schedule, list_resources
from bookings.ui.api_handlers.resource_group import get_resource_group, list_resource_groups
from bookings.ui.api_handlers.settings import get_all_settings, select_venue
from bookings.ui.api_handlers.shopping_cart import get_cart
from bookings.ui.api_handlers.social import list_published_profiles
from bookings.ui.api_handlers.user import list_my_badges
