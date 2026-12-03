# Azure path: AKS (Azure Kubernetes Service)

`main.bicep` describes the Azure side of the P43 deployment: an AKS cluster with Azure CNI and Azure network
policy, workload identity, Azure Container Registry with AcrPull for the kubelet identity, Azure Database for
PostgreSQL Flexible Server on private access, and Key Vault for secret values.

## Status: not verified

- Azure was not reachable from this workspace, so **no deployment was run**.
- The Bicep CLI (`az bicep build`) was not available, so the template was **not compiled**.
- The template is a reviewed starting point. Check API versions and SKUs against your subscription before use.

## Shape of a deployment

1. Create the resource group and the subnets (AKS nodes, PostgreSQL delegated subnet, and a private DNS zone).
2. Provide the PostgreSQL admin password from a secure pipeline variable. Do not commit it.
3. Deploy: `az deployment group create -g <rg> -f deploy/azure/main.bicep --parameters aksSubnetId=... postgresSubnetId=... postgresPrivateDnsZoneId=... postgresAdminPassword=... clusterAdminGroupObjectId=...`
4. Put the secret values in Key Vault (`agent-platform-secrets` keys: `database-url`, `auth-keys`, `ui-api-key`). Sync them into the
   cluster with the Key Vault Secrets Provider, which creates the Kubernetes Secret named in `deploy/kubernetes/secret.yaml`.
5. Push the API and UI images to ACR and pin them by digest in `deploy/kubernetes/deployment.yaml` or in `deploy/helm` values.
6. Install an ingress controller (ingress-nginx, matching `ingressClassName: nginx`) and cert-manager, then apply
   `deploy/kubernetes/` or `helm install p43 deploy/helm/p43-agent-platform`.
7. Check `/health/ready` through the ingress host, and check the HPA with `kubectl get hpa -n p43-agent`.

## Notes for reviewers

- The NetworkPolicy allows egress to PostgreSQL by CIDR (`10.240.4.0/24` in the manifests). Change it to the delegated subnet.
- `CLUSTER_ADAPTER` stays `fixture`. A live Kubernetes adapter is not implemented, so the API cannot change a real cluster yet.
- Azure Monitor, Container Insights and Entra workload identity for the API are deferred (see `docs/verification.md`).
