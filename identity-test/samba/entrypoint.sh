#!/bin/bash
# Provisions TEST.LOCAL on first start, seeds it, then runs the LDAP service in the foreground.
set -euo pipefail
: "${SAMBA_ADMIN_PASSWORD:?run make-secrets.sh first}"
rm -f /run/seeded
echo "127.0.0.1 dc1.test.local dc1" >> /etc/hosts
mkdir -p /etc/ldap; printf 'TLS_CACERT /tls/ca.pem\nTLS_REQCERT demand\n' > /etc/ldap/ldap.conf

if [ ! -f /var/lib/samba/private/sam.ldb ]; then
  # posix:eadb keeps NT ACLs in a tdb file, so the container needs no CAP_SYS_ADMIN.
  samba-tool domain provision --realm=TEST.LOCAL --domain=TEST --server-role=dc --dns-backend=NONE \
    --option="posix:eadb=/var/lib/samba/private/eadb.tdb" --host-name=dc1 --adminpass="$SAMBA_ADMIN_PASSWORD" >/tmp/provision.log 2>&1 \
    || { tail -30 /tmp/provision.log; exit 1; }
  # Samba refuses a key file that others can read; the mount's mode is the host's, so copy it.
  install -d -m 0700 /var/lib/samba/private/tls-test
  install -m 0600 /tls/server.key /var/lib/samba/private/tls-test/server.key
  install -m 0644 /tls/server.pem /tls/ca.pem /var/lib/samba/private/tls-test/
  # LDAP only: the provisioned default also starts file sharing, Kerberos and winbind.
  sed -i '/server services/d' /etc/samba/smb.conf
  sed -i '/^\[global\]/a\
\tserver services = ldap\
\tldap server require strong auth = yes\
\ttls enabled = yes\
\ttls keyfile = /var/lib/samba/private/tls-test/server.key\
\ttls certfile = /var/lib/samba/private/tls-test/server.pem\
\ttls cafile = /var/lib/samba/private/tls-test/ca.pem\
\tlog level = 1' /etc/samba/smb.conf
  /usr/local/bin/seed.sh
fi
touch /run/seeded
exec samba --foreground --no-process-group --debug-stdout
