import os, base64, secrets, time
from collections import defaultdict, deque
from starlette.responses import JSONResponse

class SecurityMiddleware:
    """Single-owner demo authentication and process-local sliding-window quotas."""
    def __init__(self, app):
        self.app=app
        self.user=os.getenv('DEMO_USER','demo')
        self.password=os.getenv('DEMO_PASSWORD','')
        self.hits=defaultdict(deque)
    async def __call__(self, scope, receive, send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        headers=dict(scope['headers']); path=scope['path']; method=scope['method']
        async def deny(code, msg, extra=None):
            await JSONResponse({'detail':msg},status_code=code,headers=extra or {})(scope,receive,send)
        if path == '/healthz' and method in ('GET', 'HEAD'):
            await JSONResponse({'status': 'ok'})(scope, receive, send)
            return
        if not self.password: return await deny(503,'Set DEMO_PASSWORD in .env')
        try:
            scheme,encoded=headers.get(b'authorization',b'').split(b' ',1)
            raw=base64.b64decode(encoded,validate=True)
            valid=scheme.lower()==b'basic' and secrets.compare_digest(raw,(self.user+':'+self.password).encode())
        except (ValueError,TypeError): valid=False
        if not valid: return await deny(401,'Authentication required',{'WWW-Authenticate':'Basic realm="Sales demo"'})
        if method=='POST':
            # Reject cross-site browser requests; CLI requests may omit Origin.
            origin=headers.get(b'origin',b'').decode(); host=headers.get(b'host',b'').decode()
            if origin and origin not in ('http://'+host,'https://'+host): return await deny(403,'Cross-origin request blocked')
            if not headers.get(b'content-type',b'').startswith(b'application/json') and path=='/api/chat': return await deny(415,'JSON required')
            bucket='benchmark' if path.startswith('/api/benchmark/') else 'chat'
            limit=10 if bucket=='benchmark' else 15
            q=self.hits[bucket]; now=time.monotonic()
            while q and q[0]<=now-60: q.popleft()
            if len(q)>=limit: return await deny(429,'Request limit reached',{'Retry-After':'60'})
            q.append(now)
        return await self.app(scope,receive,send)
