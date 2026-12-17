import os, base64, secrets, time
from collections import defaultdict, deque
from starlette.responses import JSONResponse


# Public demo: separate signed browser identity, never owner credentials.
import hashlib
import hmac
import re
from http.cookies import SimpleCookie, CookieError
from starlette.datastructures import MutableHeaders

GUEST_TTL = 24 * 60 * 60
GUEST_LIMIT = 5
GUEST_GLOBAL_LIMIT = 30

def guest_signature(password, value):
    return hmac.new(password.encode(), ('guest-v1:' + value).encode(),
                    hashlib.sha256).hexdigest()

def guest_identity(headers, password):
    try:
        cookies = SimpleCookie()
        cookies.load(headers.get(b'cookie', b'').decode())
        token = cookies['sales_guest'].value
        ident, issued, signature = token.split('.')
        value = ident + '.' + issued
        age = time.time() - int(issued)
        if (re.fullmatch(r'[0-9a-f]{32}', ident) and 0 <= age < GUEST_TTL
                and hmac.compare_digest(signature, guest_signature(password, value))):
            return ident, token
    except (ValueError, KeyError, TypeError, CookieError):
        pass
    return None, None

class SecurityMiddleware:
    """Single-owner demo authentication and process-local sliding-window quotas."""
    def __init__(self, app):
        self.app=app
        self.user=os.getenv('DEMO_USER','demo')
        self.password=os.getenv('DEMO_PASSWORD','')
        self.hits=defaultdict(deque)
        self.guest_secret=secrets.token_hex(32)
        self.guest_hits=defaultdict(deque)
        self.guest_global=deque()
        self.guest_search=deque()
    async def __call__(self, scope, receive, send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        headers=dict(scope['headers']); path=scope['path']; method=scope['method']
        async def deny(code, msg, extra=None):
            await JSONResponse({'detail':msg},status_code=code,headers=extra or {})(scope,receive,send)
        if path == '/healthz' and method in ('GET', 'HEAD'):
            await JSONResponse({'status': 'ok'})(scope, receive, send)
            return
        if not self.password: return await deny(503,'Set DEMO_PASSWORD in .env')

        # Public frontend assets only. Never authorize owner APIs here.
        if method in ('GET', 'HEAD') and (
            path in ('/demo', '/demo/') or
            re.fullmatch(r'/assets/[A-Za-z0-9_.-]+', path)
        ):
            if path.startswith('/assets/'):
                return await self.app(scope, receive, send)
            ident, token = guest_identity(headers, self.guest_secret)
            if not ident:
                ident = secrets.token_hex(16)
                value = ident + '.' + str(int(time.time()))
                token = value + '.' + guest_signature(self.guest_secret, value)
            secure = '; Secure' if os.getenv('RENDER') or scope.get('scheme') == 'https' else ''
            async def send_cookie(message):
                if message['type'] == 'http.response.start':
                    h = MutableHeaders(scope=message)
                    h.append('Set-Cookie', 'sales_guest=' + token +
                             '; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400' + secure)
                    h['Cache-Control'] = 'no-store'
                await send(message)
            return await self.app(scope, receive, send_cookie)

        if path.startswith('/api/demo/'):
            allowed = (
                (method == 'POST' and path == '/api/demo/chat') or
                (method == 'GET' and (
                    path in ('/api/demo/crm/leads', '/api/demo/knowledge/documents',
                             '/api/demo/knowledge/search', '/api/demo/benchmark/results') or
                    re.fullmatch(r'/api/demo/chat/history/[^/]+', path)
                ))
            )
            if not allowed:
                return await deny(404, 'Not available in guest demo')
            ident, _ = guest_identity(headers, self.guest_secret)
            if not ident:
                return await deny(401, 'Open /demo first to start a guest session')
            scope.setdefault('state', {})['guest_id'] = ident
            now = time.monotonic()
            if method == 'POST':
                origin = headers.get(b'origin', b'').decode()
                host = headers.get(b'host', b'').decode()
                if origin and origin not in ('http://' + host, 'https://' + host):
                    return await deny(403, 'Cross-origin request blocked')
                if not headers.get(b'content-type', b'').startswith(b'application/json'):
                    return await deny(415, 'JSON required')
                while self.guest_global and self.guest_global[0] <= now-GUEST_TTL:
                    self.guest_global.popleft()
                for k in list(self.guest_hits):
                    q = self.guest_hits[k]
                    while q and q[0] <= now-GUEST_TTL:
                        q.popleft()
                    if not q:
                        del self.guest_hits[k]
                if len(self.guest_global) >= GUEST_GLOBAL_LIMIT:
                    return await deny(429, 'Public demo daily quota reached')
                q = self.guest_hits[ident]
                if len(q) >= GUEST_LIMIT:
                    return await deny(429, 'Guest limit: five messages per 24 hours')
                q.append(now)
                self.guest_global.append(now)
            elif path == '/api/demo/knowledge/search':
                while self.guest_search and self.guest_search[0] <= now-60:
                    self.guest_search.popleft()
                if len(self.guest_search) >= 30:
                    return await deny(429, 'Public search limit reached')
                self.guest_search.append(now)
            async def no_cache(message):
                if message['type'] == 'http.response.start':
                    MutableHeaders(scope=message)['Cache-Control'] = 'no-store'
                await send(message)
            return await self.app(scope, receive, no_cache)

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
