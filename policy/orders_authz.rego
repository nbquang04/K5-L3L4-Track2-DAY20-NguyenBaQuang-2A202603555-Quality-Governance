package orders_authz

import rego.v1

default allow := false
trusted_principal := object.get(input, "principal", null)
access_request := object.get(input, "request", {})

reason := "UNKNOWN_PRINCIPAL" if {
    trusted_principal == null
} else := "UNKNOWN_PRINCIPAL" if {
    object.get(trusted_principal, "principal_id", null) != object.get(access_request, "principal_id", null)
} else := "ROLE_DENIED" if {
    object.get(trusted_principal, "role", null) != "agent"
} else := "ACTION_DENIED" if {
    object.get(access_request, "action", null) != "read"
} else := "RESOURCE_DENIED" if {
    object.get(access_request, "resource", null) != "orders_agent"
} else := "REGION_DENIED" if {
    not object.get(trusted_principal, "region", null) in {"NORTH", "CENTRAL", "SOUTH"}
} else := "REGION_DENIED" if {
    object.get(trusted_principal, "region", null) != object.get(access_request, "region", null)
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

region := trusted_principal.region if allow
