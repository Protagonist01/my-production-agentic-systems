@description('Existing private Container Apps environment in this resource group.')
param environmentName string
param location string
param appName string
@description('CFPB image with a verified linux/amd64 digest.')
param image string
@description('Optional reviewer CIDR. Empty permits access to the HTTPS sign-in page from any network.')
param reviewerNetwork string = ''
@secure()
@description('Restricted CFPB runtime DSN with sslmode=verify-full.')
param runtimeDsn string

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: environmentName
}

var hostname = '${appName}.${environment.properties.defaultDomain}'

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: appName
  location: location
  tags: { purpose: 'cfpb-evaluation-exercise' }
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      maxInactiveRevisions: 2
      secrets: [{ name: 'cfpb-runtime-dsn', value: runtimeDsn }]
      ingress: {
        external: true
        allowInsecure: false
        targetPort: 8080
        transport: 'auto'
        ipSecurityRestrictions: empty(reviewerNetwork) ? [] : [
          {
            name: 'evaluation-reviewers'
            ipAddressRange: reviewerNetwork
            action: 'Allow'
          }
        ]
      }
    }
    template: {
      containers: [
        {
          name: 'cfpb'
          image: image
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'CFPB_DEMO_HOSTNAME', value: hostname }
            { name: 'CFPB_DEMO_RUNTIME_DSN', secretRef: 'cfpb-runtime-dsn' }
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

output evaluationUrl string = 'https://${app.properties.configuration.ingress.fqdn}/evaluation'
