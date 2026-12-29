# A test Active Directory and a test SAML provider

A Samba domain controller (`TEST.LOCAL`) to try BoardHub's directory sign-in without a real Active Directory, and a
[Keycloak](#a-saml-20-identity-provider-keycloak) with the same people to try SAML 2.0 sign-in. Test
people only. It has its own compose project (`bh-identity-test`), so it never touches the BoardHub stack.

## Start and stop

```bash
cd identity-test
./make-secrets.sh                 # once: a test CA, the server certificate and random passwords, in generated/ (gitignored)
docker compose up -d --build --wait samba-ad
docker compose down               # forgets everything, Keycloak included; the next `up` starts from the same clean directory
```

About 70 MB of memory while running. LDAPS only, on `127.0.0.1:1636` (Docker Desktop cannot open 636 itself).

## The source to configure in BoardHub

Start the API with `BOARDHUB_IDENTITY_ENABLED=true` and `BOARDHUB_IDENTITY_LDAP_ALLOWED_PORTS=636,3269,389,1636`.

| Field | Value |
|---|---|
| Primary URL | `ldaps://host.docker.internal:1636` |
| CA certificate | the content of `generated/ca/ca.pem` (`generated/other-ca/ca.pem` for the "wrong CA" check) |
| Service account | `CN=svc-boardhub,OU=BoardHub,DC=test,DC=local`, password `SAMBA_SVC_PASSWORD` in `generated/samba.env` |
| Users | `OU=People,OU=BoardHub,DC=test,DC=local` |
| Groups | `OU=Groups,OU=BoardHub,DC=test,DC=local` |

`localhost` is refused on purpose: the API never connects to itself.

## Who is in it

Everyone's password is `SAMBA_USER_PASSWORD` in `generated/samba.env`.

| Login | Groups | For |
|---|---|---|
| `bh-admin` | `BoardHub-Admins` | |
| `bh-secretary` | `BoardHub-Secretaries` | |
| `bh-member` | `BoardHub-Members` | an Arabic display name |
| `bh-nested` | `BoardHub-Members-Team`, inside `BoardHub-Members` | nested groups |
| `bh-nogroup` | `BoardHub-Unmapped` | leave the group unmapped: `AUTH_NO_ACCESS` |
| `bh-disabled` | `BoardHub-Members` | a disabled account: `AUTH_DIRECTORY_DISABLED` |
| `bh-mustchange` | none | a password that must be changed first: `AUTH_DIRECTORY_PASSWORD_EXPIRED` |
| `bh-dup` | `BoardHub-Members` | the same e-mail as a local user (`SAMBA_DUP_MAIL`): must not be linked by itself |

Set `SAMBA_DUP_MAIL=<a local user's e-mail>` when running `make-secrets.sh`.

Disable and enable someone while they are signed in:

```bash
docker exec bh-identity-test-samba-ad-1 samba-tool user disable bh-member
docker exec bh-identity-test-samba-ad-1 samba-tool user enable bh-member
```

BoardHub notices at the person's next session refresh once its last check is older than
`BOARDHUB_IDENTITY_USER_CHECK_MINUTES` (10), and at the source's scheduled pass.

BoardHub passes on at most four wrong passwords per account in 30 minutes (`BOARDHUB_IDENTITY_WRONG_PASSWORDS`), then answers
`RATE_LIMITED`, the right password included. A right password before that clears the count.

## The backend's own check against it

In the backend repo, with this directory running, copy `generated/` to `target/samba/` and run the integration test
`SambaAdLiveIT` with `-Dbh.samba.url=ldaps://host.docker.internal:1636`. It is skipped without that property.

# A SAML 2.0 identity provider (Keycloak)

Keycloak 26.8.4 with one realm, `boardhub-test`, imported at each start. About 600 MB of memory while running. Plain http, on
`http://localhost:8180` only (`KEYCLOAK_PORT` for another port).

## Start and stop

```bash
cd identity-test
./make-secrets.sh                              # adds generated/keycloak.env where an older generated/ lacks it
docker compose up -d --wait keycloak           # about 20 seconds
docker compose rm -sf keycloak                 # stops and forgets it; Samba goes on
```

The administrator's console is `http://localhost:8180/admin`, user `admin`, password `KC_BOOTSTRAP_ADMIN_PASSWORD` in
`generated/keycloak.env`.

## The source to configure in BoardHub

Start the API with `BOARDHUB_IDENTITY_ENABLED=true` and `BOARDHUB_IDENTITY_SAML_ALLOW_HTTP_LOOPBACK_FOR_TESTS=true`: a sign-in
address is https everywhere else, and the API starts with it only on a development configuration
(`app.security.allow-dev-config`). `BOARDHUB_IDENTITY_PUBLIC_BASE_URL` must be the address the browser uses, port included,
such as `http://localhost:3000`.

1. Settings, identity sources: add a SAML source.
2. Its provider metadata: paste the output of `curl -s http://localhost:8180/realms/boardhub-test/protocol/saml/descriptor`
   (BoardHub fetches metadata over https only).
3. Attributes:

   | Field | Value |
   |---|---|
   | Permanent id | persistent NameID, or the attribute `employeeId` |
   | E-mail | `email` |
   | English name | `displayName` |
   | Arabic name | `displayNameAr` |
   | Groups | `groups` |

4. Save, download BoardHub's metadata for the source, and register it: `./keycloak-client.sh <the downloaded file>`. Again
   after renewing the source's certificate, and after every start of Keycloak: it forgets its clients.
5. Map a group by its name (`BoardHub-Members`), test, test sign-in with a person below, apply.
6. Turn on "the provider refuses requests that BoardHub did not sign": it is true here, `keycloak-client.sh` registers BoardHub
   with "Client signature required". Without it nobody can confirm who they are with this account when signing.

## Who is in it

The logins, groups and e-mail addresses of the table above, with the password `KEYCLOAK_USER_PASSWORD` in
`generated/keycloak.env`. Differences:

| Login | With SAML |
|---|---|
| `bh-nested` | Keycloak names only the group itself, `BoardHub-Members-Team`: map that one too |
| `bh-disabled` | Keycloak refuses at its own page; BoardHub never hears of it |
| `bh-mustchange` | Keycloak asks for a new password first |
| `bh-dup` | the e-mail of a local user (`KEYCLOAK_DUP_MAIL`, from `SAMBA_DUP_MAIL` when running `make-secrets.sh`) |

Disabling someone in Keycloak does not end their BoardHub session: SAML gives no way to ask. It ends when Keycloak's own would
(two hours here, `ssoSessionMaxLifespan`).

## The backend's own check against it

In the backend repo, with Keycloak running, copy `generated/keycloak.env` to `target/keycloak/` and run the integration test
`KeycloakSamlLiveIT` with `-Dbh.keycloak.url=http://localhost:8180`. In a container it needs Keycloak's own network
(`--network container:bh-identity-test-keycloak-1`), because Keycloak answers to `localhost` only. It is skipped without that
property.
