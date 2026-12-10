# Deployment notes

ARCHOSAUR is currently a **local, single-user lab**. Nothing has been deployed, and nothing should be deployed or published without the owner's decision (spec, sections 1 and 8).

## Running locally

See the README: the API on 127.0.0.1:8010, the Studio on 3000. CORS allows only `localhost:3000` and `127.0.0.1:3000`.

## If the owner decides to host a public demo

These are the gaps to close first; none is implemented.

1. **Compute limits.** The job queue already bounds grid size, simulated time, wall clock (180 s), queue length (4) and concurrency (1 worker). A public demo also needs per-client rate limiting and a cap on stored runs (the run folder grows without bound today).
2. **Storage.** Runs are files under `results/api_runs/`. A host needs a persistent volume and a retention policy; deletion through the API is currently open to any client.
3. **Write endpoints.** Tagging and deletion have no authentication. For a public demo, disable them or put them behind authentication.
4. **CORS and proxy.** Set the allowed origin to the deployed Studio URL, and point `ARCHOSAUR_API` (Next.js rewrite) to the API's internal address.
5. **Static vs live labelling.** If the demo serves only precomputed runs (cheaper), the existing "reused" and "precomputed" labels must remain visible; never present stored runs as live.
6. **Licences.** The model paper is CC BY 4.0 and is credited in the footer. The authors' MATLAB code has no licence and is not included. PBDB data are CC BY 4.0 (credited on the atlas). No third-party figures are used.
7. **Owner details.** LICENSE and CITATION.cff still need the copyright holder's name (open decision in PLAN.md).

## CI

`.github/workflows/ci.yml` runs on push and pull request once the repository is on GitHub. It does not deploy. It has not run yet, because the repository has no remote.
