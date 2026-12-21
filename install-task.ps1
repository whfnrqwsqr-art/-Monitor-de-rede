# Registra o MonitorRede para iniciar junto com o Windows (conta SYSTEM, sem limite de tempo,
# reiniciando sozinho se cair) e, opcionalmente, libera a porta no firewall.
param(
    [Parameter(Mandatory = $true)][string]$ExePath,
    [int]$Port = 8000,
    [switch]$Firewall
)
$ErrorActionPreference = 'Stop'
$name = 'MonitorRede'

$action    = New-ScheduledTaskAction -Execute $ExePath -WorkingDirectory (Split-Path $ExePath)
$trigger   = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null

if ($Firewall) {
    Get-NetFirewallRule -DisplayName 'Monitor de Rede' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName 'Monitor de Rede' -Direction Inbound -Protocol TCP `
        -LocalPort $Port -Action Allow | Out-Null
}

Start-ScheduledTask -TaskName $name
