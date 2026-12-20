# Installa la lettura automatica di Trade Republic (solo lettura) per il sito Patrimonio.
# Lanciato da "Installa Patrimonio TR.bat": URL e token del proprio sito arrivano in PAT_URL / PAT_TOKEN.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Passo($t) { Write-Host ''; Write-Host ">> $t" -ForegroundColor Cyan }
$utf8 = New-Object System.Text.UTF8Encoding $false
$dir = Join-Path $env:LOCALAPPDATA 'PatrimonioTR'
$self = $env:PAT_SELF
if (-not $env:PAT_URL -or -not $env:PAT_TOKEN) { throw 'Mancano i dati del sito: scarica di nuovo il programma da Impostazioni.' }

Passo 'Preparo la cartella'
New-Item -ItemType Directory -Force -Path $dir, (Join-Path $dir 'data') | Out-Null
$txt = [IO.File]::ReadAllText($self)
$n = 0
foreach ($m in [regex]::Matches($txt, '(?ms)^::FILE (\S+)\r?\n(.*?)^::FINE')) {
  $b = [Convert]::FromBase64String(($m.Groups[2].Value -replace '[^A-Za-z0-9+/=]', ''))
  [IO.File]::WriteAllBytes((Join-Path $dir $m.Groups[1].Value), $b); $n++
}
if ($n -lt 4) { throw "File del programma incompleti ($n): scarica di nuovo il programma." }
$cfg = '{"WEBAPP_URL": "' + $env:PAT_URL + '", "TOKEN": "' + $env:PAT_TOKEN + '"}'
[IO.File]::WriteAllText((Join-Path $dir 'config.json'), $cfg, $utf8)

Passo 'Controllo Python'
$py = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
if (-not (Test-Path $py)) {
  Write-Host 'Scarico Python 3.12 (circa 25 MB, una volta sola)...'
  $inst = Join-Path $env:TEMP 'python-3.12.10-amd64.exe'
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $inst
  Write-Host 'Installo Python (solo per questo utente, senza toccare altro)...'
  $p = Start-Process -FilePath $inst -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_test=0', 'Include_launcher=0', 'Shortcuts=0' -Wait -PassThru
  Remove-Item $inst -ErrorAction SilentlyContinue
  if (-not (Test-Path $py)) { throw "Installazione di Python non riuscita (codice $($p.ExitCode))." }
}

Passo 'Installo il lettore di Trade Republic (pytr)'
$venv = Join-Path $dir '.venv'
if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) { & $py -m venv $venv; if ($LASTEXITCODE) { throw 'Creazione ambiente Python non riuscita.' } }
$vpy = Join-Path $venv 'Scripts\python.exe'
& $vpy -m pip install --disable-pip-version-check -q --upgrade pip
& $vpy -m pip install --disable-pip-version-check -q 'pytr==0.4.10' requests tzdata
if ($LASTEXITCODE) { throw 'Installazione di pytr non riuscita (controlla la connessione a internet).' }

Passo 'Creo il collegamento "Accedi Trade Republic" sul desktop'
$desk = [Environment]::GetFolderPath('Desktop')
$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut((Join-Path $desk 'Accedi Trade Republic.lnk'))
$lnk.TargetPath = Join-Path $dir 'accedi.bat'; $lnk.WorkingDirectory = $dir
$lnk.Description = 'Accesso a Trade Republic per il sito Patrimonio'; $lnk.Save()

Passo 'Programmo la lettura automatica'
$me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$e = [Security.SecurityElement]
$pyw = $e::Escape((Join-Path $venv 'Scripts\pythonw.exe')); $wd = $e::Escape($dir); $u = $e::Escape($me)
$start = (Get-Date).ToString('yyyy-MM-ddT00:00:00')
$resume = "<EventTrigger><Subscription>&lt;QueryList&gt;&lt;Query Id='0' Path='System'&gt;&lt;Select Path='System'&gt;*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1]]&lt;/Select&gt;&lt;/Query&gt;&lt;/QueryList&gt;</Subscription><Delay>PT1M</Delay></EventTrigger><SessionStateChangeTrigger><StateChange>SessionUnlock</StateChange><UserId>$u</UserId><Delay>PT30S</Delay></SessionStateChangeTrigger>"
function Compito($nome, $desc, $script, $trig, $wake, $limite) {
  $x = @"
<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>$desc</Description></RegistrationInfo>
  <Principals><Principal id="Author"><UserId>$u</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>$limite</ExecutionTimeLimit><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><WakeToRun>$wake</WakeToRun>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
  </Settings>
  <Triggers>$trig</Triggers>
  <Actions Context="Author"><Exec><Command>$pyw</Command><Arguments>"$($e::Escape((Join-Path $dir $script)))"</Arguments><WorkingDirectory>$wd</WorkingDirectory></Exec></Actions>
</Task>
"@
  try { Register-ScheduledTask -TaskName $nome -Xml $x -Force | Out-Null }
  catch {
    # Se il PC non permette gli avvii alla ripresa/sblocco, tengo solo quelli a orario.
    $x2 = $x.Replace($resume, '')
    Register-ScheduledTask -TaskName $nome -Xml $x2 -Force | Out-Null
  }
}
Compito 'Patrimonio TR' 'Legge il portafoglio Trade Republic (solo lettura) e lo manda al sito Patrimonio' 'daily.py' `
  ("<CalendarTrigger><StartBoundary>$start</StartBoundary><Repetition><Interval>PT5M</Interval><Duration>P1D</Duration><StopAtDurationEnd>true</StopAtDurationEnd></Repetition><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger><LogonTrigger><Delay>PT2M</Delay><UserId>$u</UserId></LogonTrigger>" + $resume) 'false' 'PT4M'
Compito 'Patrimonio TR keepalive' 'Rinnova la sessione Trade Republic ogni ora, senza mai fare login' 'keepalive.py' `
  ("<CalendarTrigger><StartBoundary>$start</StartBoundary><Repetition><Interval>PT1H</Interval><Duration>P1D</Duration><StopAtDurationEnd>true</StopAtDurationEnd></Repetition><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger>" + $resume) 'true' 'PT5M'

Write-Host ''
Write-Host '============================================================' -ForegroundColor Green
Write-Host ' Installazione completata.' -ForegroundColor Green
Write-Host ' Ultimo passo: l''accesso a Trade Republic (si fa ora, una volta).' -ForegroundColor Green
Write-Host '============================================================' -ForegroundColor Green
Write-Host ''
Read-Host 'Premi INVIO per fare l''accesso (tieni il telefono a portata di mano)'
& cmd /c (Join-Path $dir 'accedi.bat')
