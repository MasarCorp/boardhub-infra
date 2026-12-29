# Runtime stage of boardhub-ui/Dockerfile, fed the Vite bundle built on the host (npm ci && npm run build)
# from the same origin/develop worktree, with the repo's own nginx.conf and security headers.
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-security-headers.inc /etc/nginx/snippets/security-headers.inc
COPY browser /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget --quiet --tries=1 --spider http://127.0.0.1:80/ || exit 1
