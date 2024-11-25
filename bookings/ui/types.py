from typing_extensions import TypedDict


class event_t(TypedDict):
	id: str
	subject: str
	description: str
	starts_on: str
	ends_on: str
	image: str
