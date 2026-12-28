# Samba as an Active Directory domain controller, LDAP service only. Debian's own package, no third-party image.
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends samba samba-ad-provision samba-dsdb-modules samba-vfs-modules python3-samba ldb-tools ldap-utils ca-certificates \
 && rm -rf /var/lib/apt/lists/* /etc/samba/smb.conf
COPY entrypoint.sh seed.sh /usr/local/bin/
RUN chmod 0755 /usr/local/bin/entrypoint.sh /usr/local/bin/seed.sh
EXPOSE 636
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
