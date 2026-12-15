# Deploy FabriScan to Render

The repository includes a Render Blueprint at [`render.yaml`](./render.yaml) and a root [`Dockerfile`](./Dockerfile). The web service serves the built frontend and FastAPI API from one origin, and uses Render PostgreSQL for persistent relational data.

## Deploy

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint**, connect the repository, and apply the `render.yaml` blueprint.
3. Render provisions the `fabriscan-db` PostgreSQL database, builds the frontend and backend Docker image, runs Alembic migrations at container startup, and serves the app.
4. Open the generated `https://…onrender.com` URL. The API health check is `/api/v1/health/live`.

The blueprint generates `JWT_SECRET`, enables the login-screen demo picker and seeds its four demo personas into PostgreSQL, and mounts a persistent disk for generated reports and evidence. The demo credentials are intentionally public and are for demonstration only; turn off `ENABLE_DEMO_ACCOUNTS` and set `VITE_ENABLE_DEMO_ACCOUNTS=false` during a frontend build before using the service for real users. `DATABASE_URL` is taken from the Render database and normalized to the async SQLAlchemy and synchronous Alembic drivers by the backend configuration. TimescaleDB is not required; it is optional on hosts that support the extension.

For local standalone/offline work, `Backend/start-local.ps1` still explicitly selects SQLite. For online local development, run PostgreSQL and configure `DATABASE_URL` in `Backend/.env` (see [`Backend/.env.example`](./Backend/.env.example)).

The Render service uses the Starter plan because persistent disks are not available on the free web-service plan. Database pricing and retention depend on the plan selected in Render; verify the current plan details before creating the Blueprint.
