@description('Existing Container Apps environment name in this resource group.')
param environmentName string
var location = 'canadacentral'
param appName string
@description('Supply image pinned by linux/amd64 digest.')
param image string
@description('Required operator network IPv4 address.')
@minLength(7)
param reviewerAddress string
param scenarioAt string
@secure()
@description('Restricted runtime PostgreSQL DSN with sslmode=verify-full.')
param runtimeDsn string

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: environmentName
}

var hostname = '${appName}.${environment.properties.defaultDomain}'

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: appName
  location: location
  tags: {
    purpose: 'supply-sim-recording'
  }
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      maxInactiveRevisions: 2
      secrets: [{ name: 'supply-runtime-dsn', value: runtimeDsn }]
      ingress: {
        external: true
        allowInsecure: false
        targetPort: 8080
        transport: 'auto'
        ipSecurityRestrictions: [
          {
            name: 'recording-workstation'
            ipAddressRange: '${reviewerAddress}/32'
            action: 'Allow'
          }
        ]
      }
    }
    template: {
      containers: [
        {
          name: 'supply'
          image: image
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'SUPPLY_DEMO_HOSTNAME', value: hostname }
            { name: 'SUPPLY_SCENARIO_AT', value: scenarioAt }
            { name: 'SUPPLY_DEMO_RUNTIME_DSN', secretRef: 'supply-runtime-dsn' }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health/live'
                port: 8080
                httpHeaders: [{ name: 'Host', value: hostname }]
              }
              periodSeconds: 15
              timeoutSeconds: 3
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/health/ready'
                port: 8080
                httpHeaders: [{ name: 'Host', value: hostname }]
              }
              periodSeconds: 10
              timeoutSeconds: 4
            }
          ]
        }
      ]
      scale: { minReplicas: 0, maxReplicas: 1 }
    }
  }
}

output walkthrough string = 'https://${app.properties.configuration.ingress.fqdn}/'
