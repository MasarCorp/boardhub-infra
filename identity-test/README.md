# A test Active Directory

A Samba domain controller (`TEST.LOCAL`) to try BoardHub's directory sign-in without a real Active Directory. Test
people only. It has its own compose project (`bh-identity-test`), so it never touches the BoardHub stack.

## Start and stop

```bash
cd identity-test
./make-secrets.sh                 # once: a test CA, the server certificate and random passwords, in generated/ (gitignored)
docker compose up -d --build --wait
docker compose down               # forgets everything; the next `up` starts from the same clean directory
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
