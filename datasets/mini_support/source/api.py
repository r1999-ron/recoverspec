def create_ticket(request, cases):
    row = {}
    row["fingerprint"] = request["submission_key"]
    cases.append(row)

def search_ticket(request, cases):
    return [row for row in cases if row["fingerprint"] == request["intake_fingerprint"]]
