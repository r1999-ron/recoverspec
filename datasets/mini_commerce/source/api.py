def create_payment(request, store):
    row = {}
    row["external_reference"] = request["client_reference"]
    store.append(row)

def find_transactions(request, store):
    return [row for row in store if row["external_reference"] == request["external_reference"]]
