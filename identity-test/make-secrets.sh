#!/bin/bash
# Generates what the test directory needs, once, into ./generated (gitignored): a test CA, the server
# certificate, a second CA that signed nothing (for the "wrong CA" check) and random passwords, Keycloak's included.
# Run again with --force to replace everything.
set -euo pipefail
cd "$(dirname "$0")"
OUT=generated
umask 077
pw() { echo "Aa1-$(openssl rand -hex 14)"; }

keycloak() { # the administrator of the test Keycloak and the one password of its test people
  {
    echo "KC_BOOTSTRAP_ADMIN_USERNAME=admin"
    echo "KC_BOOTSTRAP_ADMIN_PASSWORD=$(pw)"
    echo "KEYCLOAK_USER_PASSWORD=$(pw)"
    echo "KEYCLOAK_DUP_MAIL=${SAMBA_DUP_MAIL:-member@example.test}"
  } > "$OUT/keycloak.env"
}

if [ -f "$OUT/samba.env" ] && [ "${1:-}" != "--force" ]; then
  # A directory made before Keycloak was added gets only what it lacks.
  if [ -f "$OUT/keycloak.env" ]; then echo "$OUT already exists (use --force to replace it)"; else keycloak; echo "Added $OUT/keycloak.env"; fi
  exit 0
fi
rm -rf "$OUT"; mkdir -p "$OUT/tls" "$OUT/ca"

ca() { # directory, common name
  openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 365 -subj "/CN=$2" -keyout "$1/ca.key" -out "$1/ca.pem" \
    -config <(printf '[req]\ndistinguished_name=dn\nx509_extensions=v3\n[dn]\n[v3]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n') 2>/dev/null
}
ca "$OUT/ca" "BoardHub identity test CA"
mkdir "$OUT/other-ca"; ca "$OUT/other-ca" "BoardHub identity test CA (wrong one)"

openssl req -new -newkey rsa:2048 -nodes -sha256 -subj "/CN=dc1.test.local" -keyout "$OUT/tls/server.key" -out "$OUT/server.csr" 2>/dev/null
openssl x509 -req -in "$OUT/server.csr" -CA "$OUT/ca/ca.pem" -CAkey "$OUT/ca/ca.key" -set_serial 0x"$(openssl rand -hex 12)" -sha256 -days 365 \
  -extfile <(printf 'basicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:dc1.test.local,DNS:localhost,DNS:host.docker.internal\n') \
  -out "$OUT/tls/server.pem" 2>/dev/null
cp "$OUT/ca/ca.pem" "$OUT/tls/ca.pem"
rm "$OUT/server.csr"

{
  echo "SAMBA_ADMIN_PASSWORD=$(pw)"
  echo "SAMBA_SVC_PASSWORD=$(pw)"
  echo "SAMBA_USER_PASSWORD=$(pw)"
  echo "SAMBA_DUP_MAIL=${SAMBA_DUP_MAIL:-member@example.test}"
} > "$OUT/samba.env"
keycloak
echo "Generated $OUT/ (never commit it). Upload $OUT/ca/ca.pem as the source's CA certificate."
