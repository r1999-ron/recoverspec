def book_flight(request, bookings):
    row = {}
    row["pax_ref"] = request["traveler_token"]
    bookings.append(row)

def search_booking(request, bookings):
    return [row for row in bookings if row["pax_ref"] == request["passenger_reference"]]
