"""Render entry point: serve the existing API and compiled React on one origin."""
import os
from sqlalchemy.engine import make_url
from fastapi.staticfiles import StaticFiles

# Neon supplies a libpq URL; asyncpg uses the ssl argument instead.
raw = os.environ['DATABASE_URL']
url = make_url(raw).set(drivername='postgresql+asyncpg')
query = dict(url.query)
query.pop('sslmode', None)
query.pop('channel_binding', None)
query['ssl'] = 'verify-full'
os.environ['DATABASE_URL'] = url.set(query=query).render_as_string(hide_password=False)
if not os.environ.get('DEMO_PASSWORD'):
    raise RuntimeError('DEMO_PASSWORD must be configured')
from main import app
app.mount('/', StaticFiles(directory='/app/web', html=True), name='frontend')
