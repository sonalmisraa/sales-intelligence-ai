from pathlib import Path
import secrets,re
p=Path('.env')
if not p.exists(): raise SystemExit('Run this from your existing sales-agent folder containing .env')
s=p.read_text()
if not re.search(r'^DEMO_PASSWORD=\S+',s,re.M):
    s=re.sub(r'^DEMO_(USER|PASSWORD)=.*\n?','',s,flags=re.M)
    password=secrets.token_urlsafe(24)
    p.write_text(s.rstrip()+'\nDEMO_USER=demo\nDEMO_PASSWORD='+password+'\n')
    p.chmod(0o600)
    print('Demo username: demo\nDemo password: '+password+'\nSave privately; do not share or commit.')
else: print('Demo password already configured in .env; unchanged.')
