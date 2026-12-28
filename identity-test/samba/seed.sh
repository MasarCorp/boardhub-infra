#!/bin/bash
# Test people and groups. No real names. Passwords come from generated/samba.env.
set -euo pipefail
: "${SAMBA_USER_PASSWORD:?}" "${SAMBA_SVC_PASSWORD:?}"
BASE="DC=test,DC=local"

samba-tool domain passwordsettings set --complexity=on --min-pwd-age=0 --max-pwd-age=0 >/dev/null
samba-tool ou create "OU=BoardHub,$BASE" >/dev/null
samba-tool ou create "OU=People,OU=BoardHub,$BASE" >/dev/null
samba-tool ou create "OU=Groups,OU=BoardHub,$BASE" >/dev/null

user() { # login, given name, surname, mail
  samba-tool user create "$1" "$SAMBA_USER_PASSWORD" --userou="OU=People,OU=BoardHub" \
    --given-name="$2" --surname="$3" --mail-address="$4" >/dev/null
}
user bh-admin     Test Admin     bh-admin@test.local
user bh-secretary Test Secretary bh-secretary@test.local
user bh-member    عضو تجريبي      bh-member@test.local
user bh-nested    Test Nested    bh-nested@test.local
user bh-nogroup   Test Nogroup   bh-nogroup@test.local
user bh-disabled  Test Disabled  bh-disabled@test.local
user bh-mustchange Test MustChange bh-mustchange@test.local
# The same e-mail as a local BoardHub user: it must never be linked by itself.
user bh-dup       Test Duplicate "${SAMBA_DUP_MAIL:-member@example.test}"
# The read-only service account BoardHub binds with: an ordinary user, outside the People OU.
samba-tool user create svc-boardhub "$SAMBA_SVC_PASSWORD" --userou="OU=BoardHub" >/dev/null

for g in BoardHub-Admins BoardHub-Secretaries BoardHub-Members BoardHub-Members-Team BoardHub-Unmapped; do
  samba-tool group add "$g" --groupou="OU=Groups,OU=BoardHub" >/dev/null
done
samba-tool group addmembers BoardHub-Admins bh-admin >/dev/null
samba-tool group addmembers BoardHub-Secretaries bh-secretary >/dev/null
samba-tool group addmembers BoardHub-Members bh-member,bh-disabled,bh-dup,BoardHub-Members-Team >/dev/null
samba-tool group addmembers BoardHub-Members-Team bh-nested >/dev/null   # nested: only the in-chain rule finds it
samba-tool group addmembers BoardHub-Unmapped bh-nogroup >/dev/null
samba-tool user disable bh-disabled >/dev/null
samba-tool user setpassword bh-mustchange --newpassword="$SAMBA_USER_PASSWORD" --must-change-at-next-login >/dev/null
echo "seeded TEST.LOCAL: 8 people, 5 groups, 1 service account"
