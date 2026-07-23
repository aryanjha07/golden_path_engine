# Golden Path Engine — hosted dashboard

This is the cloud-hostable demonstration surface for Golden Path Engine. It
turns a plain-English service request into a typed intent, an approved Golden
Path, a resource plan, policy results, and a safe manifest preview.

The public site intentionally stops at the approval boundary. Real Kubernetes
apply and destroy operations remain in the authenticated Python CLI in the
parent project.

## Commands

```bash
npm ci
npm run dev
npm run build
npm test
```

The production build targets the Cloudflare Worker-compatible Sites runtime.
