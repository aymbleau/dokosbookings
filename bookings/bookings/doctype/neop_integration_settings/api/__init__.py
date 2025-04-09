# api = NeopApi()
# start = get_datetime()
# assert start
# end = start + timedelta(hours=1)
# espaces: list[neop_espace_t] = api.list_espaces()
# reservation = api.new_reservation(
# 	area=espaces[0]["id"],
# 	name="test api",
# 	start=start,
# 	end=end,
# )
# ids = NeopReservationId.from_reservation(reservation)
# reservation = api.edit_reservation(
# 	ids=ids,
# 	name="test api",
# 	start=start + timedelta(hours=3),
# 	end=end + timedelta(hours=3),
# )
# print(api.code_reservation(ids))
# api.delete_reservation(ids)
