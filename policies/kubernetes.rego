package goldenpath.kubernetes

import rego.v1

# These policies mirror the self-contained Python evaluator. They can be run
# with OPA/Conftest when those tools are available in CI.

deny contains message if {
    some i
    input.kind in {"Deployment", "StatefulSet", "DaemonSet"}
    container := input.spec.template.spec.containers[i]
    endswith(container.image, ":latest")
    message := sprintf("container %q uses a mutable latest tag", [container.name])
}

deny contains message if {
    some i
    input.kind in {"Deployment", "StatefulSet", "DaemonSet"}
    container := input.spec.template.spec.containers[i]
    container.securityContext.runAsNonRoot != true
    message := sprintf("container %q must run as non-root", [container.name])
}

deny contains message if {
    some i
    input.kind in {"Deployment", "StatefulSet", "DaemonSet"}
    container := input.spec.template.spec.containers[i]
    container.securityContext.allowPrivilegeEscalation != false
    message := sprintf("container %q permits privilege escalation", [container.name])
}

deny contains message if {
    input.kind == "Service"
    input.metadata.labels["app.kubernetes.io/component"] in {"database", "cache"}
    input.spec.type != "ClusterIP"
    message := "database and cache services must be private ClusterIP services"
}

deny contains message if {
    input.kind == "Secret"
    count(object.get(input, "stringData", {})) > 0
    message := "generated plans must not persist plaintext secret data"
}
