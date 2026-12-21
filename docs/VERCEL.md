# Deploy BugFlow on Vercel

The repository root contains the BugFlow application. The separate
`investment-planner/` prototype is excluded from this deployment.

## Setup

1. Provision a PostgreSQL database with a pooled connection URL and TLS.
   Use a separate database for Preview and Production.
2. Import the repository into Vercel with the root directory set to the
   repository root. The Python entry point is configured in `pyproject.toml`.
   Leave the framework, build and output settings at their defaults.
3. Set these environment variables in each deployment environment.
   - `DATABASE_URL` is the PostgreSQL connection URL, including the provider's
     TLS parameters.
   - `BUGFLOW_ADMIN_USERNAME` is the initial admin username, for example
     `projectadmin`.
   - `BUGFLOW_ADMIN_PASSWORD` is a unique secret of at least 16 characters.
   - `BUGFLOW_ADMIN_NAME` is the admin's display name.
   - `BUGFLOW_WEBHOOK_SECRET` is optional and enables signed CI callbacks.
4. Deploy and open `/api/health`. It should report PostgreSQL and production
   mode. Sign in using the configured admin account.

The first request initializes the schema and creates the admin in an empty
database. Demo accounts are disabled on Vercel. Changing the bootstrap
password after initialization does not change an existing account's password.
Keep secrets in Vercel environment settings and back up the database.

## Limits and operations

- Vercel requires durable external storage. The app refuses to use local
  SQLite on Vercel. Local development still uses SQLite when `DATABASE_URL`
  is unset.
- Vercel Functions have request and response size limits. The default request
  limit is 4.5 MB. Keep attachments below that limit on Vercel. Large workspace
  responses or downloads can also exceed the platform limit.
- The workspace is saved as a single snapshot. Concurrent edits can overwrite
  one another. Use a single editor at a time until versioned writes are added.
- The existing Docker deployment remains available for a persistent
  single-instance installation.

See [Vercel's Python runtime](https://vercel.com/docs/functions/runtimes/python)
and [function limits](https://vercel.com/docs/functions/limitations).
