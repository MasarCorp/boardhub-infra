# BoardHub on Kubernetes — kubectl runbook

Plain, portable manifests that deploy the whole BoardHub stack on **any**
Kubernetes cluster (EKS, GKE, Alibaba ACK, Oracle OKE, kind, minikube). No Helm,
no Kustomize, no cloud-specific fields.

> These manifests were validated with `kubectl apply --dry-run=client` only.
> **No cloud access was used to test them — validate on your own cluster.**

The topology follows `docker-compose.dev.yml`: 6 services. Redis is left out because nothing
in the api or ai-services uses it.

These manifests are the production shape, so they differ from compose on purpose: no demo seed,
no dev hint, no default tenant, signup and API docs off, and the api refuses to boot on published
or missing secrets. `boardhub.example.com` is a placeholder until the real domain is known.

| Component | Kind | Image | Port(s) | Persistence |
|---|---|---|---|---|
| postgres | StatefulSet | `pgvector/pgvector:pg15` | 5432 | 5Gi PVC |
| minio | StatefulSet | `minio/minio:latest` | 9000, 9001 | 10Gi PVC |
| opensearch | StatefulSet | `opensearchproject/opensearch:2.17.1` | 9200 | 10Gi PVC |
| api | Deployment, 2 replicas | `ghcr.io/masarcorp/boardhub-api:develop` | 8080 | — |
| ai-services | Deployment | `ghcr.io/masarcorp/boardhub-ai-services:develop` | 8081 | 10Gi PVC (model cache) |
| ui | Deployment, 2 replicas | `ghcr.io/masarcorp/boardhub-ui:develop` | 80 | — |

Everything runs in the `boardhub` namespace. Services talk to each other by
in-cluster DNS Service name (`postgres`, `minio`, `opensearch`, `api`,
`ai-services`) — no hardcoded IPs.

`ai-services` stays at 1 replica: it has a single-node model cache, and a run in progress lives in
one pod, so a second replica would break agent resume.

---

## 1. Prerequisites

- **kubectl** ≥ 1.24 and a working kubeconfig (`kubectl get nodes` succeeds).
- A running **Kubernetes cluster** with at least ~4 vCPU / ~6 GiB allocatable
  (OpenSearch + the JVM api + ai-services are the heavy ones).
- A **default StorageClass** for dynamic PVC provisioning
  (`kubectl get storageclass` shows one marked `(default)`). If none is default,
  see [Per-cloud notes](#6-per-cloud-notes).
- Ability to set **`vm.max_map_count=262144`** for OpenSearch. The manifest does
  this with a privileged initContainer; if your cluster blocks privileged pods,
  use the node-level workaround in [Per-cloud notes](#6-per-cloud-notes).
- A **GitHub token with `read:packages`** — the `ghcr.io/masarcorp/*` images are
  private.

---

## 2. Create namespace, pull secret, and app secret

```bash
# 2a. Namespace
kubectl apply -f k8s/namespace.yaml

# 2b. GHCR image pull secret (private images). Use a PAT with read:packages.
kubectl create secret docker-registry ghcr-creds \
  --namespace boardhub \
  --docker-server=ghcr.io \
  --docker-username='<your-github-username>' \
  --docker-password='<GHCR_TOKEN>' \
  --docker-email='<you@example.com>'

# 2c. App secret. PREFERRED: create it imperatively (values never touch git).
#     The full command with every key is in k8s/secret.example.yaml.
kubectl create secret generic boardhub-secrets \
  --namespace boardhub \
  --from-literal=POSTGRES_DB=magales \
  --from-literal=POSTGRES_USER=magales \
  --from-literal=POSTGRES_PASSWORD='CHANGE-ME' \
  --from-literal=DB_USER=magales \
  --from-literal=DB_PASSWORD='CHANGE-ME' \
  --from-literal=JWT_SECRET="$(openssl rand -base64 48)" \
  --from-literal=MINIO_ROOT_USER=magales \
  --from-literal=MINIO_ROOT_PASSWORD='CHANGE-ME-secret' \
  --from-literal=S3_ACCESS_KEY=magales \
  --from-literal=S3_SECRET_KEY='CHANGE-ME-secret' \
  --from-literal=AI_SERVICE_HMAC_SECRET="$(openssl rand -base64 48)" \
  --from-literal=MAGALES_SERVICE_USERNAME='CHANGE-ME-service-account' \
  --from-literal=MAGALES_SERVICE_PASSWORD='CHANGE-ME' \
  --from-literal=SAYNEE_WEBHOOK_SECRET='' \
  --from-literal=BOOTSTRAP_SUPER_ADMIN_EMAIL='' \
  --from-literal=BOOTSTRAP_SUPER_ADMIN_PASSWORD='' \
  --from-literal=OPENROUTER_API_KEY='' \
  --from-literal=ANTHROPIC_API_KEY='' \
  --from-literal=GROQ_API_KEY=''
```

Constraints (they share credentials): `POSTGRES_USER/PASSWORD` == `DB_USER/PASSWORD`,
`MINIO_ROOT_USER/PASSWORD` == `S3_ACCESS_KEY/SECRET_KEY`, and
`AI_SERVICE_HMAC_SECRET` must be identical for api and ai-services.

The api refuses to boot if `JWT_SECRET` or `AI_SERVICE_HMAC_SECRET` is blank, under 32 bytes, or
contains any of `change-me`, `changeme`, `secret`, `placeholder`, `example` or `please`, in any case.
Use a generated value. Set `BOOTSTRAP_SUPER_ADMIN_EMAIL` and `BOOTSTRAP_SUPER_ADMIN_PASSWORD` before
the first boot: with no demo seed they create the only way in, an operator at
`platform.<your domain>`.

The service account is one username that ai-services uses for every tenant. A tenant without that
user gets empty AI tools for now (F46, F62). Keep it apart from any person's username, and from
`admin`, the operator's default: a wrong service password counts as a failed login against whoever
has that name, and five lock them. After a refused login ai-services waits an hour before trying
that tenant again, or until it restarts.

> Alternatively, edit `k8s/secret.example.yaml` and
> `kubectl apply -f k8s/secret.example.yaml` — fine for a throwaway eval, but it
> puts secrets in a file. Do not commit real values. The JWT and HMAC values in
> that file are blank, so the api will not boot until you fill them in.

---

## 3. Deploy

Recommended order: **namespace → secrets/config → stateful → apps.**

```bash
# config (namespace + secret already created in step 2)
kubectl apply -f k8s/configmap.yaml

# stateful/infra
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/minio.yaml
kubectl apply -f k8s/opensearch.yaml

# app services
kubectl apply -f k8s/api.yaml
kubectl apply -f k8s/ai-services.yaml
kubectl apply -f k8s/ui.yaml

# network policies
kubectl apply -f k8s/networkpolicy.yaml
```

Or apply everything at once (kubectl orders by kind well enough; readiness
probes and restarts absorb the startup race):

```bash
kubectl apply -f k8s/
```

> Skip `secret.example.yaml` in a bulk apply if you created the Secret
> imperatively in step 2c (otherwise the template's placeholder values overwrite
> your real ones). e.g. `kubectl apply -f k8s/ --prune` is **not** recommended;
> just delete the example file locally or apply the specific files above.

> **First boot on an empty database:** two api pods start together, and only the migrations take
> a lock. Hibernate's schema update and the bootstrap runner can collide, and the losing pod
> crashes and restarts. To avoid the noise, start with
> `kubectl scale -n boardhub deployment/api --replicas=1` and scale back to 2 once it is ready.

> **Upgrading a database that already holds the demo seed:** the api refuses to boot while an ACTIVE
> or timed-locked user holds a seeded password, and the admin UI is down at that point, so this takes
> SQL. If it only holds demo data, start again on an empty database, which is the only way to get the
> `platform` operator: `BootstrapRunner` does nothing once any tenant exists. To keep the data, set a
> new bcrypt hash on a SUPER_ADMIN you keep, then deactivate the rest. The two seeded hashes are in
> `SeededCredentialCheck.java`, and the demo tenants stay:
> `kubectl exec -n boardhub postgres-0 -- psql -U magales -d magales -c "UPDATE users SET status = 'INACTIVE', locked_until = NULL WHERE password_hash IN ('<hash a>', '<hash b>')"`
> Do not set `APP_SECURITY_ALLOW_DEV_CONFIG` to get past this.

> **Upgrading a cluster that already runs Redis:** remove it by hand. This also deletes its data,
> which nothing reads:
> `kubectl delete -n boardhub statefulset/redis service/redis pvc/redisdata-redis-0`

---

## 4. Verify

```bash
# Watch pods come up (postgres/minio/opensearch first, then apps).
kubectl get pods -n boardhub -w

# All should reach Running + READY 1/1:
kubectl get pods -n boardhub

# If a pod is stuck, inspect it:
kubectl describe pod -n boardhub <pod>
kubectl logs -n boardhub <pod>
```

Hit the health endpoints via port-forward:

```bash
# api → {"status":"UP"}
kubectl port-forward -n boardhub svc/api 8080:8080 &
curl http://localhost:8080/api/actuator/health

# ai-services → health JSON
kubectl port-forward -n boardhub svc/ai-services 8081:8081 &
curl http://localhost:8081/v1/health

# opensearch → cluster health (green/yellow)
kubectl port-forward -n boardhub svc/opensearch 9200:9200 &
curl http://localhost:9200/_cluster/health

# UI in the browser
kubectl port-forward -n boardhub svc/ui 8082:80 &
# open http://localhost:8082
```

(Stop the forwards with `kill %1 %2 …` or `pkill -f port-forward`.)

### Authorisation modes

Each `@RequiresPermission` module runs in `OFF`, `SHADOW` (log `AUTHZ_SHADOW_DENY`, refuse nothing)
or `ENFORCE` (log `AUTHZ_DENY`, answer 403 code `PERMISSION_DENIED`). Step 5 wave 1 sets AUDIT,
ROLES, SETTINGS and USERS to `ENFORCE` in `configmap.yaml`; every module not listed there stays
`SHADOW`, the API default. Modes are global for the deployment (every tenant at once) and are read
once at boot, so a change needs a restart:

```bash
# Roll back one module: set its value to "SHADOW" in k8s/configmap.yaml, then
kubectl apply -f k8s/configmap.yaml
kubectl -n boardhub rollout restart deployment/api
kubectl -n boardhub rollout status deployment/api

# Check every pod (one AUTHZ_MODES line each, and they must match):
kubectl -n boardhub logs -l app.kubernetes.io/name=api --prefix --tail=-1 | grep AUTHZ_MODES
```

During a rolling restart the two replicas briefly disagree. `api.yaml` passes
`APP_AUTHZ_SERVICE_ACCOUNT_USERNAMES` from the Secret key `MAGALES_SERVICE_USERNAME` (optional), so
would-be denials by the ai-services login are marked `serviceAccount=true` (F46); with the key
empty, the boot line shows `serviceAccounts=0`. Still waiting before they can enforce: DECISIONS
and TASKS (assignee record rules), DOCUMENTS (the knowledge-base upload question), the modules the
assistant writes to (F46), and the rest until their shadow logs are explained. See AI-ROADMAP §7.

---

## Exposing the UI

Default is `ClusterIP` (in-cluster only). Two portable ways to expose it — pick one:

**Option A — Ingress (recommended).** Requires an Ingress controller in the
cluster, and a real domain with a wildcard DNS record. Replace
`boardhub.example.com` in `k8s/ingress.yaml` and in `k8s/configmap.yaml`
(`APP_TENANCY_HOST_SUFFIXES`, `APP_TENANCY_VERIFICATION_BASE_URL`), set
`ingressClassName` to your controller, then:

```bash
# The certificate must cover both <your domain> and *.<your domain>.
kubectl create secret tls boardhub-tls -n boardhub --cert=<fullchain.pem> --key=<privkey.pem>
kubectl apply -f k8s/ingress.yaml
```

A tenant is reached at `<slug>.<your domain>` and the operator at `platform.<your domain>`. In a
browser the bare domain resolves to no tenant, because the default tenant is off and the UI sends no
header. That is not an access rule: a client sending `X-Tenant-Slug` still selects a tenant there, and
the password and the token's tenant check still apply.

All traffic targets the `ui` Service; nginx inside the ui image forwards `/api/`
to the api Service, so one backend covers both.

**Option B — LoadBalancer Service.** Change the `ui` Service in `k8s/ui.yaml`:

```yaml
spec:
  type: LoadBalancer   # was: ClusterIP
```

```bash
kubectl apply -f k8s/ui.yaml
kubectl get svc -n boardhub ui -w   # wait for EXTERNAL-IP
```

> The LoadBalancer **annotation differs per cloud** (internal-vs-internet, health
> checks, etc.). We deliberately do NOT hardcode one. Add the annotation your
> cloud needs under `metadata.annotations` of the `ui` Service.

---

## Network policies

`k8s/networkpolicy.yaml` denies everything in the namespace, then allows only the paths the stack
uses (the list is at the top of the file). OpenSearch has no auth, so this is its only protection.

Enforcement depends on your CNI. A cluster without NetworkPolicy support applies the objects and
ignores them, so prove it:

```bash
# From a pod with no allowed path: must time out.
kubectl run np-probe -n boardhub --rm -it --restart=Never --image=busybox:1.36 -- \
  wget -T3 -qO- http://opensearch:9200

# From ai-services, which is allowed: must answer.
kubectl exec -n boardhub deploy/ai-services -- \
  python -c "import urllib.request as u; print(u.urlopen('http://opensearch:9200', timeout=3).status)"
```

---

## 5. Teardown

```bash
# Remove workloads but keep the namespace/secret:
kubectl delete -f k8s/

# Or nuke everything including PVCs (wipes DB/search/object data):
kubectl delete namespace boardhub
```

> Deleting the namespace deletes the PVCs and therefore all persisted data.
> To keep data, delete Deployments/StatefulSets but leave the PVCs.

---

## 6. Per-cloud notes

Only three things typically need per-cloud attention. **Not tested on live
clouds — validate on yours.**

| Cloud | Default StorageClass | LoadBalancer / Ingress | vm.max_map_count |
|---|---|---|---|
| **EKS** (AWS) | Install the EBS CSI driver; set `gp3`/`gp2` as default (older clusters have none). | `type: LoadBalancer` → NLB via AWS LB Controller (annotations e.g. `service.beta.kubernetes.io/aws-load-balancer-type: external`). Ingress: `ingressClassName: alb`. | Privileged initContainer usually works on managed node groups; else set via a launch-template/user-data or a node DaemonSet. |
| **GKE** | `standard-rwo` is default — nothing to do. | `type: LoadBalancer` gives a GCP L4 LB out of the box. Ingress: `ingressClassName: gce`. | Works on standard node pools. On **Autopilot**, privileged pods/host sysctls are restricted — prefer a node pool that allows it, or a bootstrap DaemonSet. |
| **Alibaba ACK** | `alicloud-disk-essd` (or `-available`); confirm one is default. | `type: LoadBalancer` provisions an SLB (annotations `service.beta.kubernetes.io/alibaba-cloud-loadbalancer-*`). Ingress: nginx or ALB Ingress. | Privileged initContainer generally allowed on ACK node pools. |
| **Oracle OKE** | `oci-bv` (block volume) — confirm default. | `type: LoadBalancer` provisions an OCI LB (annotations `oci.oraclecloud.com/load-balancer-*`, e.g. shape). Ingress: nginx. | Privileged initContainer works on standard OKE nodes. |

**Setting a StorageClass explicitly** (if you have no default, or want a specific
one): add `storageClassName: <name>` under each PVC's `spec` — that's the
`volumeClaimTemplates` in `postgres.yaml`/`minio.yaml`/`opensearch.yaml`
and the standalone PVC in `ai-services.yaml`.

**If privileged pods / host sysctls are blocked** (some managed/hardened
clusters), remove the `initContainers` block from `k8s/opensearch.yaml` and set
`vm.max_map_count` at the node level instead — e.g. a privileged DaemonSet that
runs `sysctl -w vm.max_map_count=262144`, a node bootstrap script, or the node
image's kernel config. Without this OpenSearch fails its bootstrap memory check.

**Enabling `bootstrap.memory_lock`** (off here for portability): it needs an
unlimited `memlock` ulimit which Kubernetes can't grant portably. If your nodes
allow it, set the env back to `"true"` in `opensearch.yaml` and add
`securityContext.capabilities.add: ["IPC_LOCK"]` plus node-level `LimitMEMLOCK=infinity`.
Heap is pinned via `-Xms512m -Xmx512m`, so leaving it off is safe for correctness.

---

## Notes on values

- **DB name / usernames are `magales`**, not `boardhub` — these are load-bearing
  (JDBC URL) and mirror the compose file. A rebrand is a separate pass.
- **Resource requests/limits are tunable starting points**, sized from the compose
  hints (OpenSearch 512m heap, JVM api, heavy faster-whisper). Adjust for your load.
- **ai-services does not connect to Postgres directly** — it reaches the DB
  through the api (`MAGALES_INTERNAL_BASE_URL`), matching the compose env block.
