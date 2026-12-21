# Para o MonitorRede, remove a inicialização automática e a regra de firewall.
$name = 'MonitorRede'
Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
Get-Process -Name 'MonitorRede' -ErrorAction SilentlyContinue | Stop-Process -Force
Get-NetFirewallRule -DisplayName 'Monitor de Rede' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
