# Golden Path Engine

A self-contained internal developer platform that translates natural-language
application requirements into a strict intent, resolves an approved Golden Path,
generates deterministic Kubernetes infrastructure, evaluates security policies,
and deploys only after explicit approval.

**Live demo:** [golden-path-engine-site.aryanjha-dev.workers.dev](https://golden-path-engine-site.aryanjha-dev.workers.dev)

The public React demo provides safe, read-only planning and manifest previews.
The complete planning, simulation and optional Kubernetes execution workflow is
available through the authenticated local Python CLI.

This repository is a working local MVP. It uses no Python dependencies, runs
offline, includes an optional Ollama adapter, generates real Kubernetes manifests,
and provides both a CLI and a browser dashboard.

## What is implemented

- Strict `ApplicationIntent` intermediate representation
- Schema-constrained Ollama parser with deterministic offline fallback
- Five versioned Golden Paths
- Deterministic Kubernetes manifest compiler
- Built-in policy evaluator plus equivalent OPA/Rego policies
- Plan IDs derived from intent, template version and output
- Plaintext-secret-free plans
- Explicit plan/apply/destroy approval boundary
- Safe simulation executor
- Optional `kubectl` executor
- Persistent local plan/deployment state
- Local dashboard with a simulation-only API
- Tests covering parsing, injection resistance, compilation, policy enforcement,
  state, lifecycle and deterministic output

## Quick start

Python 3.11 or newer is the only requirement for planning and simulation.

```bash
cd golden-path-engine

python3 -m pathengine catalog

python3 -m pathengine plan --provider rules --name orders-api \
  "Create a public Python FastAPI service with a private PostgreSQL database and autoscaling between 2 and 6 replicas"
```

The generated plan is written to:

```text
generated/<plan-id>/intent.json
generated/<plan-id>/manifest.yaml
generated/<plan-id>/plan.json
```

Apply it to the simulator:

```bash
python3 -m pathengine apply <plan-id> --mode simulate --yes
python3 -m pathengine deployments
python3 -m pathengine status dep-<plan-id>
python3 -m pathengine destroy dep-<plan-id> --yes
```

The simulator deliberately does not change Docker, Kubernetes or cloud state.

## Dashboard

```bash
python3 -m pathengine serve
```

Open `http://127.0.0.1:8787`. The browser interface can generate plans and run
simulations. It cannot perform Kubernetes apply or destroy operations.

## Local model

The default `auto` provider attempts a local Ollama service and falls back to the
offline parser when it is unavailable.

```bash
export PATHENGINE_OLLAMA_MODEL="your-installed-model"
python3 -m pathengine parse --provider ollama \
  "Create a private Python API called inventory-api"
```

The model must produce JSON matching the complete `ApplicationIntent` schema.
Model output is parsed and validated; it is never executed as code or accepted as
Kubernetes/Terraform configuration.

## Kubernetes sandbox

Install Docker, `kind` and `kubectl`, then create a local cluster:

```bash
kind create cluster --name golden-path
```

For an application without a database:

```bash
python3 -m pathengine apply <plan-id> --mode kubernetes --yes
```

For PostgreSQL, provide a password at apply time. It is passed to `kubectl` over
standard input and is not written to the plan or state file:

```bash
export PATHENGINE_DB_PASSWORD="a-long-local-sandbox-password"
python3 -m pathengine apply <plan-id> --mode kubernetes --yes
```

Redis-backed paths use `PATHENGINE_REDIS_PASSWORD` in the same way.

Public paths generate a TLS Ingress for `<app>.sandbox.local`. A local ingress
controller, DNS/hosts mapping and TLS Secret are environment responsibilities.
For a simple local smoke test, use the port-forward command printed after apply.
Horizontal autoscaling also requires Kubernetes Metrics Server.

## Security model

Natural-language requests are untrusted. They can only populate fields from a
closed schema. They cannot:

- inject shell commands;
- add arbitrary Kubernetes resources;
- choose template filesystem paths;
- disable policy checks;
- provide raw YAML or Terraform;
- persist credentials in generated plans;
- trigger apply without explicit approval.

Generated workloads use explicit image tags, non-root UIDs, dropped capabilities,
disabled privilege escalation, resource bounds, private database/cache services,
and default-deny network policies.

“Secure by default” does not mean “unhackable.” This is a local educational MVP,
not a production control plane.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

If OPA is installed, the reference Rego policies can also be exercised separately:

```bash
opa test policies
```

## Project structure

```text
pathengine/
  models.py       strict intent and lifecycle models
  parser.py       Ollama and deterministic parsers
  catalog.py      approved Golden Paths
  compiler.py     Kubernetes compiler
  policy.py       self-contained policy evaluator
  planner.py      plan creation and artifact output
  executor.py     simulation and kubectl executors
  state.py        atomic local state store
  cli.py          command-line interface
  web.py          local HTTP API/dashboard
policies/         OPA/Rego policy equivalents
sample-app/       dependency-free example application
tests/            unit and end-to-end tests
site/             React and Cloudflare Workers public demonstration
```

See [docs/architecture.md](docs/architecture.md) for trust boundaries and design
decisions.

## Deliberate limitations

- Kubernetes is the only implemented infrastructure target.
- The compiler supports a closed catalog rather than arbitrary resources.
- TLS certificates and ingress controllers are not provisioned.
- The local state store is single-host, not highly available.
- The built-in evaluator is authoritative in the zero-dependency build; Rego is a
  CI integration reference.
- There is no organization identity provider, remote state, approval workflow or
  cloud billing integration.

These boundaries keep the project demonstrable and safe. A production evolution
would add PostgreSQL-backed control-plane state, OIDC/RBAC, remote workers, signed
catalog releases, cloud provider adapters, audit export, quotas and multi-tenant
isolation.
