# Supplylane on Streamlit Community Cloud

Use Python 3.12 and streamlit_app.py. Keep the app private. This is a demonstration with fictional data and simulated payments.

The component displays the existing portal templates. Django handles requests inside the Streamlit process through HTTPX WSGITransport. Each browser session has its own cookie jar. Refreshing the browser starts a new Streamlit session. Use the in-app links for navigation. The local launcher remains separate.

## Community Cloud secrets

Configure these as top-level secrets through the hosting dashboard. Never commit credentials.

- SUPPLYLANE_DB holds the PostgreSQL connection URL for a dedicated empty database with TLS. Without it SQLite is temporary on Community Cloud.
- SUPPLYLANE_SECRET holds a unique random Django secret. Without it sessions expire on process restart.
- SUPPLYLANE_ADMIN_PASSWORD sets the initial owner password. Use a unique password of at least 16 characters. On the first run the app creates an owner account if no superuser exists. Remove this bootstrap secret once the persistent database is initialized. Change passwords through Django administration.

Migrations and the six sample products initialize at startup. Proofs and catalogue uploads are database records. Limit uploads to small fictional files for demos. No existing user accounts, proofs, registrations, orders or local secrets are included.
