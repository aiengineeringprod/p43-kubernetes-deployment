// AKS path for the P43 agent platform. Not deployed or compiled in this workspace: Azure was not reachable.
// Creates: Azure Container Registry, an AKS cluster (Azure CNI, Azure network policy, OIDC and workload identity),
// Azure Database for PostgreSQL Flexible Server (private access only), and Key Vault for the Secret values.
// The Kubernetes manifests in deploy/kubernetes, or the Helm chart, are applied to the cluster afterwards.
targetScope = 'resourceGroup'

@description('Short prefix for resource names, lowercase letters and digits only.')
@minLength(3)
@maxLength(12)
param prefix string = 'p43agent'

param location string = resourceGroup().location

@description('Kubernetes version. Pick a version that AKS currently supports in your region.')
param kubernetesVersion string = '1.31'

@description('Subnet for AKS nodes. Must be large enough for the Azure CNI pod IPs.')
param aksSubnetId string

@description('Delegated subnet for the PostgreSQL Flexible Server.')
param postgresSubnetId string

@description('Private DNS zone ID for PostgreSQL, for example privatelink.postgres.database.azure.com.')
param postgresPrivateDnsZoneId string

@secure()
@description('PostgreSQL administrator password. Supply it from a secure pipeline variable. It is not stored in git.')
param postgresAdminPassword string

@description('Object ID of the Entra group allowed to manage the cluster.')
param clusterAdminGroupObjectId string

var suffix = uniqueString(resourceGroup().id)
var aksName = '${prefix}-aks-${suffix}'
var acrName = replace('${prefix}acr${suffix}', '-', '')
var pgName = '${prefix}-pg-${suffix}'
var kvName = take('${prefix}kv${suffix}', 24)

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Standard' }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Enabled'
  }
}

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: kvName
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enablePurgeProtection: true
    softDeleteRetentionInDays: 30
    publicNetworkAccess: 'Enabled'
  }
}

resource aks 'Microsoft.ContainerService/managedClusters@2024-09-01' = {
  name: aksName
  location: location
  identity: { type: 'SystemAssigned' }
  sku: { name: 'Base', tier: 'Standard' }
  properties: {
    kubernetesVersion: kubernetesVersion
    dnsPrefix: aksName
    enableRBAC: true
    aadProfile: {
      managed: true
      enableAzureRBAC: true
      adminGroupObjectIDs: [ clusterAdminGroupObjectId ]
    }
    oidcIssuerProfile: { enabled: true }
    securityProfile: {
      workloadIdentity: { enabled: true }
    }
    agentPoolProfiles: [
      {
        name: 'system'
        mode: 'System'
        count: 2
        vmSize: 'Standard_D2s_v5'
        osType: 'Linux'
        type: 'VirtualMachineScaleSets'
        enableAutoScaling: true
        minCount: 2
        maxCount: 4
        vnetSubnetID: aksSubnetId
      }
    ]
    networkProfile: {
      networkPlugin: 'azure'
      networkPolicy: 'azure'
      loadBalancerSku: 'standard'
    }
    addonProfiles: {
      azureKeyvaultSecretsProvider: {
        enabled: true
        config: { enableSecretRotation: 'true' }
      }
    }
  }
}

resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: pgName
  location: location
  sku: { name: 'Standard_B2s', tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: 'p43admin'
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: 32 }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    network: {
      delegatedSubnetResourceId: postgresSubnetId
      privateDnsZoneArmResourceId: postgresPrivateDnsZoneId
      publicNetworkAccess: 'Disabled'
    }
    highAvailability: { mode: 'Disabled' }
  }
}

resource pgDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: pg
  name: 'p43'
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
}

// AcrPull for the cluster's kubelet identity, so pods pull by digest without a registry password.
var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, aks.id, acrPullRoleId)
  scope: acr
  properties: {
    principalId: aks.properties.identityProfile.kubeletidentity.objectId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
  }
}

output aksName string = aks.name
output acrLoginServer string = acr.properties.loginServer
output keyVaultName string = kv.name
output postgresFqdn string = pg.properties.fullyQualifiedDomainName
