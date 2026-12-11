# Run from any directory. Uses the local Docker Desktop Kubernetes context only.
$ErrorActionPreference = 'Stop'
$ctx = 'docker-desktop'
$base = $PSScriptRoot
foreach ($file in @('.secrets.env', '.langfuse.env')) {
    if (-not (Test-Path (Join-Path $base $file))) { throw 'Run python lab3/prepare.py first.' }
}
kubectl --context $ctx get nodes
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop Kubernetes is not ready.' }
kubectl --context $ctx apply -f (Join-Path $base 'k8s/namespace.yaml')
if ($LASTEXITCODE -ne 0) { throw 'Namespace creation failed.' }
foreach ($secret in @('pad-secrets', 'pad-langfuse')) {
    $file = if ($secret -eq 'pad-secrets') { '.secrets.env' } else { '.langfuse.env' }
    $source = Join-Path $base $file
    $manifest = kubectl --context $ctx -n pad create secret generic $secret "--from-env-file=$source" --dry-run=client -o yaml
    if ($LASTEXITCODE -ne 0) { throw 'Secret generation failed.' }
    $manifest | kubectl --context $ctx apply -f -
    if ($LASTEXITCODE -ne 0) { throw 'Secret apply failed.' }
    Remove-Variable manifest
}
kubectl --context $ctx apply -k (Join-Path $base 'k8s')
if ($LASTEXITCODE -ne 0) { throw 'Manifest apply failed.' }
kubectl --context $ctx -n pad get deployments,services,pods,pvc
