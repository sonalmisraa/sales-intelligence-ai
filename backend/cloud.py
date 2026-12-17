"""Render entry point: serve the existing API and compiled React on one origin."""
import os
from sqlalchemy.engine import make_url
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Neon supplies a libpq URL; asyncpg uses the ssl argument instead.
raw = os.environ['DATABASE_URL']
url = make_url(raw).set(drivername='postgresql+asyncpg')
query = dict(url.query)
query.pop('sslmode', None)
query.pop('channel_binding', None)
if url.host in ('db', 'localhost', '127.0.0.1'):
    query['ssl'] = 'disable'
else:
    query['ssl'] = 'verify-full'
os.environ['DATABASE_URL'] = url.set(query=query).render_as_string(hide_password=False)
if not os.environ.get('DEMO_PASSWORD'):
    raise RuntimeError('DEMO_PASSWORD must be configured')
from main import app
@app.get('/demo', include_in_schema=False)
@app.get('/demo/', include_in_schema=False)
async def public_demo():
    return FileResponse('/app/web/index.html')

app.mount('/', StaticFiles(directory='/app/web', html=True), name='frontend')
