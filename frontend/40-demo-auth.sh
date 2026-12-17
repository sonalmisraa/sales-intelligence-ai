#!/bin/sh
set -eu
: "${DEMO_PASSWORD:?Set DEMO_PASSWORD in .env}"
: "${DEMO_USER:=demo}"
printf '%s\n' "$DEMO_PASSWORD" | htpasswd -niB "$DEMO_USER" > /etc/nginx/demo.htpasswd
chmod 644 /etc/nginx/demo.htpasswd
