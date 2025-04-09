# Copyright (c) 2025, Dokos SAS and Contributors
# For license information, please see license.txt

from typing import TypedDict


class ExpiredTokenError(Exception):
	pass


class neop_espace_t(TypedDict):
	id: int
	name: str
	timeZone: str
	indicatif: str
	isClose: int
	unknownAccess: int
	type: int


class neop_reservation_t(TypedDict):
	id: int
	start: str
	end: str
	name: str
	area: int
	usager: list


class NeopReservationId:
	area: int | str
	reservation: int | str

	def __init__(self, area: int | str, reservation: int | str):
		self.area = area
		self.reservation = reservation

		if not self.area or not isinstance(self.area, int | str):
			raise ValueError("Neop: area must be a non-zero integer-like")
		if not self.reservation or not isinstance(self.reservation, int | str):
			raise ValueError("Neop: reservation must be a non-zero integer-like")

	@classmethod
	def from_string(cls, s: str):
		splits = [int(x) for x in s.split("@")]
		return cls(splits[1], splits[0])

	@classmethod
	def from_reservation(cls, resa: neop_reservation_t):
		return cls(resa["area"], resa["id"])

	def to_string(self):
		return f"{self.reservation}@{self.area}"

	def __str__(self) -> str:
		return self.to_string()


if NeopReservationId(123, 456).to_string() != "456@123":
	raise AssertionError("invalid serialization for NeopReservationId")

if NeopReservationId(123, 456).__dict__ != {"area": 123, "reservation": 456}:
	raise AssertionError("invalid serialization for NeopReservationId")
