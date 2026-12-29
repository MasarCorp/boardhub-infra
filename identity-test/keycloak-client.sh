#!/bin/bash
# Registers a BoardHub SAML source at the test Keycloak, from the metadata file BoardHub gives for it (Settings, identity
# source, "download metadata"). Run it again after renewing the source's certificate: the client is replaced.
#   ./keycloak-client.sh ~/Downloads/boardhub-saml-metadata.xml
set -euo pipefail
cd "$(dirname "$0")"
FILE=${1:?usage: keycloak-client.sh <boardhub-saml-metadata.xml>}
[ -r "$FILE" ] || { echo "cannot read $FILE" >&2; exit 1; }
[ -r generated/keycloak.env ] || { echo "run ./make-secrets.sh first" >&2; exit 1; }
docker compose exec -T keycloak sh -c 'cat > /tmp/sp.xml' < "$FILE"
docker compose exec -T keycloak bash -s <<'IN'
set -euo pipefail
K="/opt/keycloak/bin/kcadm.sh"; C="--config /tmp/kcadm.config"
$K config credentials $C --server "http://localhost:$KC_HTTP_PORT" --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null 2>&1
$K create client-description-converter $C -r boardhub-test -b "$(cat /tmp/sp.xml)" -o > /tmp/client.json 2>/tmp/err || { cat /tmp/err >&2; exit 1; }
ID=$(sed -n 's/.*"clientId" *: *"\([^"]*\)".*/\1/p' /tmp/client.json | head -1)
[ -n "$ID" ] || { echo "Keycloak did not understand the metadata" >&2; exit 1; }
OLD=$($K get clients $C -r boardhub-test -q clientId="$ID" --fields id --format csv --noquotes)
[ -z "$OLD" ] || $K delete "clients/$OLD" $C -r boardhub-test
# RSA-SHA256 over the response and the assertion, a persistent NameID whatever is asked for, no encryption.
$K create clients $C -r boardhub-test -f /tmp/client.json -s enabled=true -s 'attributes."saml.assertion.signature"=true' -s 'attributes."saml.server.signature"=true' \
  -s 'attributes."saml.signature.algorithm"=RSA_SHA256' -s 'attributes."saml_name_id_format"=persistent' -s 'attributes."saml_force_name_id_format"=true' \
  -s 'attributes."saml.encrypt"=false' >/dev/null 2>/tmp/err || { cat /tmp/err >&2; exit 1; }
rm -f /tmp/kcadm.config /tmp/sp.xml /tmp/client.json /tmp/err
echo "registered $ID"
IN
