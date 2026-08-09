def provision_vm(request, instances):
    row = {}
    row["tenant_marker"] = request["deployment_token"]
    instances.append(row)

def find_instance(request, instances):
    return [row for row in instances if row["tenant_marker"] == request["tenant_marker"]]
