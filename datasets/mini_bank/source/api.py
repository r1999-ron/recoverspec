def transfer_funds(request, ledger):
    entry = {}
    entry["memo"] = request["remittance_note"]
    ledger.append(entry)

def find_transfer_by_reference(request, ledger):
    return [entry for entry in ledger if entry["memo"] == request["statement_memo"]]
