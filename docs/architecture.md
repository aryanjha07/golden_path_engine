# Architecture

## Trust boundary

Natural-language input is untrusted. The parser may suggest values only inside
the `ApplicationIntent` schema. It cannot provide commands, manifests, policy
overrides, credentials, provider arguments, or arbitrary template paths.

```text
untrusted text
     |
     v
strict ApplicationIntent schema
     |
     v
approved Golden Path resolver
     |
     v
deterministic manifest compiler
     |
     v
policy evaluation
     |
     v
plan + explicit approval
     |
     v
simulation or Kubernetes API
```

The parser is deliberately replaceable. `rules` is deterministic and works
offline. `ollama` uses schema-constrained local inference. `auto` attempts the
local model and safely falls back to the rules parser.

## Intermediate representation

`ApplicationIntent` is the compiler IR. It is deliberately smaller than the
Kubernetes API. Adding a new user-controlled infrastructure capability requires:

1. a typed schema field;
2. validation rules;
3. an approved catalog mapping;
4. deterministic compilation logic;
5. positive and negative policy tests.

## Planning

A plan ID is a SHA-256 digest of the normalized intent, Golden Path version and
rendered manifest. Generating the same plan produces the same ID. Plans contain
no database passwords. Kubernetes apply reads required credentials from the
process environment and sends a Secret directly to `kubectl` over standard
input.

## State machine

```text
PLANNED ---------> APPLIED/READY ---------> DESTROYED
   |
   +-------------> POLICY_DENIED
```

The simulator records lifecycle state without changing external infrastructure.
The Kubernetes executor requires both an explicit mode selection and `--yes`.
The dashboard is intentionally limited to simulation.

## Current Golden Paths

- Python API
- Python API with PostgreSQL
- Python worker with Redis
- Node API
- Node API with PostgreSQL

Every generated namespace has a default-deny NetworkPolicy. Workloads run as a
non-root UID, drop Linux capabilities, disable privilege escalation, set resource
bounds, use explicit image tags, and use private database/cache services.
