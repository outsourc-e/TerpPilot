<#
Sets TerpPilot up. Everything goes into this folder (.venv, src/shell/node_modules, data/), except programs you say yes to and the speech
models, which go where their own makers put them. Running it again repairs or changes a setup, and goes on where a cut-off one stopped.

  install.cmd                                            asks what you want
  install.cmd -Brain claude -Voice chatgpt -Yes          your Claude and ChatGPT plans, no questions
  install.cmd -Brain local -Voice local -Yes             nothing leaves this PC. Finds Ollama, LM Studio, llama.cpp or vLLM by itself
  install.cmd -Brain local -Model qwen3.6:35b -Address http://127.0.0.1:11434/v1 -Voice local -Yes
  install.cmd -Brain api -Address https://openrouter.ai/api/v1 -Key OPENROUTER_API_KEY -Model vendor/model -Voice local -Yes

  -Yes        no questions; also installs the missing programs below. Never accepts anything for you beyond that
  -Gpu        on, off or auto: speech recognition on an NVIDIA card (about 1.3 GB more to download)
  -Shortcut   puts TerpPilot on your desktop
  -Keep       leaves data/setup.toml as it is
#>
param(
    [ValidateSet('', 'claude', 'chatgpt', 'api', 'local')][string]$Brain = '',
    [ValidateSet('', 'chatgpt', 'local', 'none')][string]$Voice = '',
    [string]$Model = '', [string]$Address = '', [string]$Key = '', [ValidateSet('', 'anthropic', 'openai')][string]$Maker = '',
    [ValidateSet('auto', 'on', 'off')][string]$Gpu = 'auto',
    [switch]$Yes, [switch]$Shortcut, [switch]$Keep
)
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'        # its progress bar makes a download many times slower
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$Py = Join-Path $Venv 'Scripts\python.exe'
$Half = Join-Path $Venv 'unfinished'            # there while packages go in. Still there at the next start: that was cut off
$User = $env:USERPROFILE                        # not $HOME, which is a network drive on some company PCs
$Stopped = 'The security software on this PC stopped this step. TerpPilot does not work around that.'
$env:PYTHONUTF8 = '1'
$env:PYTHONHOME = $env:PYTHONPATH = $null         # another Python on this PC may have set these for all of them, and then none but that one starts

function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
function Note($text) { Write-Host "    $text" -ForegroundColor DarkGray }
function Warn($text) { Write-Host "    $text" -ForegroundColor Yellow }
function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host ''; exit 1 }
function Ask-Yes($text) {
    if ($Yes) { return $true }
    if (-not [Console]::IsInputRedirected) { return (Read-Host "    $text [Y/n]") -notmatch '^\s*n' }
    $said = [Console]::In.ReadLine()            # nobody there is a no
    Write-Host "    $text [Y/n] $(if ($null -eq $said) { 'nobody is here to answer, so no' } else { $said })"
    return $null -ne $said -and $said -notmatch '^\s*n'
}
function Get-Why($text) {       # what usually stands behind a failed download, and what to do about it
    switch -Regex ($text) {
        'No space left|ENOSPC|WinError 112|not enough space' { return 'The disk is full. Make room and run this again.' }
        '\b407\b|ProxyError|Tunnel connection failed|ProxyNameResolution' { return 'The proxy of your network said no. Set the variable HTTPS_PROXY to its address (your IT knows it), open a new window and run this again.' }
        'CERTIFICATE_VERIFY|SSLError|TrustFailure|SecureChannel' { return 'Something on the way opens the encrypted connection: a company network or an antivirus. Try another network, or ask whoever manages this PC.' }
        'WinError 225|0x800700E1|contains a virus|potentially unwanted' { return $Stopped }
        'WinError 206|WinError 3\]|Long Path' { return "The folder's name is too long for Windows. Move the folder to $User\TerpPilot and run install.cmd there." }
        'WinError 5\]|WinError 32\]|PermissionError|being used by another' { return 'Another program holds a file in this folder, often an antivirus that is still looking at it. Wait a minute and run this again.' }
        'NewConnectionError|getaddrinfo|timed out|ConnectionError|NameResolution|ConnectFailure|Timeout|ConnectionReset|IncompleteRead' { return 'The download did not get through. Check the internet connection and run this again: what is here already stays.' }
        'from versions: none' { return 'pypi.org did not answer, or has nothing for this Python. Check the internet connection and run this again. If it stays like this, install Python 3.11 (64-bit), delete the folder .venv and try once more.' }
        'No matching distribution|Microsoft Visual C\+\+' { return 'There is no ready-made package for this Python. Install Python 3.11 (64-bit) next to it, delete the folder .venv and run this again.' }
    }
    return 'The lines above say why. Run this again once that is solved: what is here already stays.'
}
function Update-Path {      # a program that was installed a moment ago is not on this window's path yet. Each folder once: cmd ignores a path that is too long
    $all = (@([Environment]::GetEnvironmentVariable('Path', 'Machine'), [Environment]::GetEnvironmentVariable('Path', 'User'), $env:Path) -join ';') -split ';'
    $env:Path = ($all | Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\') } | Select-Object -Unique) -join ';'
}
function Get-Program($id, $name, [string[]]$More) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { return }
    if (-not (Ask-Yes "$name is missing. Install it with winget?")) { return }
    winget install -e --id $id --accept-source-agreements --accept-package-agreements @More | Out-Host
    if ($LASTEXITCODE -ne 0 -and $More) { winget install -e --id $id --accept-source-agreements --accept-package-agreements | Out-Host }
    Update-Path
}
function Get-File($url, $to) {
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))         # it cannot write into a folder with [ ] in its name
    try { Invoke-WebRequest -UseBasicParsing $url -OutFile $temp -ErrorAction Stop; Move-Item -LiteralPath $temp $to -Force -ErrorAction Stop; return $true }
    catch {
        Remove-Item -LiteralPath $temp -ErrorAction SilentlyContinue
        Note "$url : $($_.Exception.Message)"; Warn (Get-Why "$($_.Exception.Status) $($_.Exception.Message)"); return $false }
}
function Start-Theirs($name, $url, $page, [string[]]$More) {     # somebody else's own installer: saved where you can read it, then run from there
    $file = Join-Path $Root "data\installers\$name.ps1"
    $null = New-Item -ItemType Directory -Force (Split-Path $file)
    if (Get-File $url $file) {
        Note "$url is saved as $file and runs from there. That can take a minute"
        $script = "$(Get-Content -LiteralPath $file -Raw -ErrorAction SilentlyContinue)"
        $known = @($More | Where-Object { $_ -and $script.Contains("[switch]`$$($_.TrimStart('-'))") })         # one that it does not know would stop it at once
        $told = @(powershell -NoProfile -ExecutionPolicy Bypass -File $file @known *>&1 | ForEach-Object { "$_" })
        $told | Set-Content -LiteralPath "$file.txt" -Encoding UTF8
        if (-not (Test-Path -LiteralPath $file) -or (Get-Why ($told -join "`n")) -eq $Stopped) { Warn $Stopped; $script:Blocked = $true }
        $told | Select-Object -Last 12 | ForEach-Object { Note $_ }
    }
    $script:Page = "The maker's own page shows other ways to get it: $page. Then run install.cmd -Keep."
}
function Find-Python {      # 64-bit, for Intel and AMD: the packages come for no other
    $ask = 'import sys, sysconfig, ssl, ensurepip; print(sys.executable if (3, 11) <= sys.version_info[:2] <= (3, 14) and sysconfig.get_platform() == ''win-amd64'' else str())'
    $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'         # the newer "py" would install what it does not find, without asking
    $places = @(foreach ($v in '3.11', '3.12', '3.13', '3.14') {
            , @('py', "-$v")
            foreach ($d in "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles) { , @("$d\Python$($v.Replace('.', ''))\python.exe") }
        }) + , @('python')
    $was = [Console]::OutputEncoding
    try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch {}        # or a user name with an accent comes back broken
    try {
        foreach ($p in $places) {
            if (-not (Get-Command $p[0] -ErrorAction SilentlyContinue)) { continue }
            $exe = "$(& $p[0] @($p | Select-Object -Skip 1) -c $ask 2>$null)".Trim()
            if ($LASTEXITCODE -eq 0 -and $exe -and (Test-Path -LiteralPath $exe)) { return $exe }
        }
    }
    finally { try { [Console]::OutputEncoding = $was } catch {} }
}
function Install-Packages([string[]]$What) {        # says what is big, so that nobody thinks it hangs, and everything if it fails
    $all = New-Object 'Collections.Generic.List[string]'
    $null = New-Item -ItemType File -Force $Half
    & $Py -m pip install --disable-pip-version-check --progress-bar off @What 2>&1 | ForEach-Object {
        $all.Add("$_")
        if ("$_" -match '^\s*Downloading (\S+?)-\d\S* \((\d[\d.]* MB)\)') { Note "$($Matches[1]), $($Matches[2])" }
    }
    $ok = $LASTEXITCODE -eq 0
    Remove-Item -LiteralPath $Half -ErrorAction SilentlyContinue
    if ($ok) { return $true }
    $all | Where-Object { $_ -match 'error' } | Select-Object -Last 6 | ForEach-Object { Note $_ }
    $script:Why = Get-Why ($all -join "`n")
    return $false
}

Write-Host ''
Write-Host "  TerpPilot $(Get-Content -LiteralPath (Join-Path $Root 'VERSION') -ErrorAction SilentlyContinue)".TrimEnd() -ForegroundColor Green -NoNewline; Write-Host '  Talk to your PC. It does the rest.'

# ---- can it work here at all? ----
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { Stop-Here 'Whoever manages this PC has limited PowerShell, and this cannot work with that. Ask them to allow this folder, or use another PC.' }
if ([Environment]::OSVersion.Version.Build -lt 19041) { Stop-Here 'TerpPilot needs Windows 11, or at least Windows 10 version 2004. Run Windows Update first.' }
if ($Root.StartsWith('\\')) { Stop-Here "This folder is on a network. Move it to this PC, for example to $User\TerpPilot, and run install.cmd there." }
$room = 105                     # the longest file inside has about 150 letters, and Windows stops at 259
if ($Root.Length -gt $room -and (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -ErrorAction SilentlyContinue).LongPathsEnabled -ne 1) {
    Stop-Here "The name of this folder is too long for Windows ($($Root.Length) letters, $room fit). Move it to $User\TerpPilot, for example, and run install.cmd there."
}
$test = Join-Path $Root ('.can-write-' + $PID)
try { [IO.File]::WriteAllText($test, ''); [IO.File]::Delete($test) }
catch { Stop-Here "Nothing can be written into $Root. Move the folder to $User\TerpPilot and run install.cmd there. You do not need to be an administrator." }
Set-Location -LiteralPath $Root
$me = [Security.Principal.WindowsIdentity]::GetCurrent()
if (([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {            # with somebody else's password? Then all of it would land in their account
    $desk = Get-CimInstance Win32_Process -Filter "Name='explorer.exe' and SessionId=$((Get-Process -Id $PID).SessionId)" -ErrorAction SilentlyContinue | Select-Object -First 1
    $whose = if ($desk) { (Invoke-CimMethod -InputObject $desk -MethodName GetOwner -ErrorAction SilentlyContinue).User }
    if ($whose -and $whose -ne $me.Name.Split('\')[-1]) { Stop-Here "This window runs as $($me.Name), but $whose is signed in to Windows and would not find it. Run install.cmd without 'as administrator': it does not need that." }
}
$busy = @(Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith("$Venv\", 'OrdinalIgnoreCase') })
if ($busy) {
    $does = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $busy.Id -contains $_.ProcessId -and $_.CommandLine -notmatch 'terppilot\.py' })
    if ($does.CommandLine -match ' -m (pip|venv) |src\\(configure|doctor|accounts)\.py') { Stop-Here 'Setup is running in another window already. Let it finish there, or close that window and run this again.' }
    if ($does) { Stop-Here 'TerpPilot is running. Right-click its icon next to the clock, choose Quit, then run this again.' }
    Stop-Here 'Another app, such as Claude or Codex, is using TerpPilot at the moment. Close that app, then run this again.'
}
if ($env:OneDrive -and $Root.StartsWith("$env:OneDrive\", 'OrdinalIgnoreCase')) { Warn "OneDrive copies everything in this folder to the cloud, and thousands of files are coming. $User\TerpPilot is a better place for it." }
if (-not (Test-Path -LiteralPath $Venv)) {
    foreach ($d in @($Root, $User | ForEach-Object { [IO.Path]::GetPathRoot($_) } | Select-Object -Unique)) {
        $free = (New-Object IO.DriveInfo $d).AvailableFreeSpace / 1GB
        if ($free -lt 3) { Stop-Here ('It needs about 3 GB, and drive {0} has {1:0.0} GB left. Make room, then run this again.' -f $d, $free) }
    }
}

# ---- a company's proxy stands in Windows' settings, where the programs below do not look ----
try {
    [Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials
    $way = "$([Net.WebRequest]::GetSystemWebProxy().GetProxy('https://pypi.org/'))".TrimEnd('/')
    if ($way -and $way -ne 'https://pypi.org' -and -not $env:HTTPS_PROXY) {
        $env:HTTPS_PROXY = $way; $env:HTTP_PROXY = $way
        if (-not $env:NO_PROXY) { $env:NO_PROXY = 'localhost,127.0.0.1,::1' }
        Note "This PC goes out through a proxy, $way, and so does this setup. Claude Code and Codex may need the variable HTTPS_PROXY set to it later on"
    }
}
catch {}

# ---- a Python of its own ----
$good = $false
if ((Test-Path -LiteralPath $Py) -and -not (Test-Path -LiteralPath $Half)) { $null = & $Py -c 'import pip' 2>$null; $good = $LASTEXITCODE -eq 0 }
if (-not $good) {
    $found = Find-Python
    if (-not $found) { Get-Program 'Python.Python.3.11' 'Python 3.11' @('--scope', 'user'); $found = Find-Python }
    if (-not $found) { Stop-Here "Python 3.11 is needed, next to any other Python you have. Get the 'Windows installer (64-bit)' from https://www.python.org/downloads/release/python-3119/, click Install Now (no administrator needed), then run this again." }
    if (Test-Path -LiteralPath $Venv) { Say 'Its own Python was cut off halfway, or the one it came from is gone. Making it again' } else { Say 'Making a Python of its own, in .venv' }
    & $found -m venv --clear $Venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Py)) { Stop-Here "That did not work. The lines above say why. If they say 'access denied': move the folder to $User\TerpPilot and try there. Windows protects some folders, such as Documents." }
}

# ---- which parts. First, so that all questions come before the long wait ----
$configure = Join-Path $Root 'src\configure.py'
if (-not $Keep) {
    Say 'What it runs on'
    $choice = @()
    foreach ($p in @{ brain = $Brain; voice = $Voice; model = $Model; address = $Address; key = $Key; maker = $Maker }.GetEnumerator()) {
        if ($p.Value) { $choice += "--$($p.Key)"; $choice += $p.Value }
    }
    if ($Yes) { $choice += '--yes' }
    & $Py $configure @choice
    if ($LASTEXITCODE -ne 0) { Stop-Here 'Nothing was changed in data/setup.toml. Do what stands above, then run this again: it goes on from here.' }
}
$uses = "$(& $Py $configure --uses)"
if ($LASTEXITCODE -ne 0) { Stop-Here "$($uses.Trim()) Correct it, or run install.cmd without -Keep and choose again." }
$uses = $uses -split '\s+'

# ---- what else is missing ----
$driver = Join-Path $env:LOCALAPPDATA 'Programs\Cua\cua-driver\bin\cua-driver.exe'
$cua = -not (Test-Path -LiteralPath $driver)
if ($cua) {
    Say 'Cua Driver: it does the clicking and typing (open source, by Cua)'
    $cua = Ask-Yes 'Run its official installer, https://cua.ai/driver/install.ps1?'
    if (-not $cua) { Note 'Left out. Without it TerpPilot can talk, but not press or type anything.' }
}
$accounts = Join-Path $Root 'src\accounts.py'
$plans = @{
    claude  = @{ name = 'Claude'; app = 'Claude Code'; what = 'Claude Code: your Claude plan is reached through it'; from = 'https://claude.ai/install.ps1'; page = 'https://code.claude.com/docs/en/setup'
        with = 'winget'; pack = 'install', '-e', '--id', 'Anthropic.ClaudeCode', '--accept-source-agreements', '--accept-package-agreements' }
    chatgpt = @{ name = 'ChatGPT'; app = 'Codex'; what = 'Codex CLI: your ChatGPT plan and the live voice are reached through it'; from = 'https://chatgpt.com/codex/install.ps1'; page = 'https://learn.chatgpt.com/docs/codex/cli'
        with = 'npm.cmd'; pack = 'install', '-g', '@openai/codex' }
}
$get = @()
foreach ($who in 'claude', 'chatgpt') {
    if ($uses -notcontains $who -or "$(& $Py $accounts $who)" -ne 'missing') { continue }
    $p = $plans[$who]
    Say $p.what
    $p.easy = [bool](Get-Command $p.with -ErrorAction SilentlyContinue)
    if (Ask-Yes $(if ($p.easy) { "Install it with $($p.with.Replace('.cmd', '')), $($p.pack | Where-Object { $_ -match '[./]' })?" } else { "Run its official installer, $($p.from)?" })) { $get += $who }
    else { Note "Left out. TerpPilot cannot start without it: run install.cmd again for it, or to choose something else than $($p.name)." }
}
$card = $Gpu -eq 'on'
if ($uses -contains 'ears') {
    if ($Gpu -eq 'auto' -and (Test-Path -LiteralPath (Join-Path $Venv 'Lib\site-packages\nvidia'))) { $card = $true }          # as it was
    elseif ($Gpu -eq 'auto' -and -not $Keep -and (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
        $mb = 0; $null = [int]::TryParse("$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>$null | Select-Object -First 1)".Trim(), [ref]$mb)
        if ($uses -contains 'home' -and $mb -ge 6000 -and $mb -lt 14000) { Say 'Speech recognition'; Note "Your card has $([Math]::Round($mb / 1024)) GB, and the model needs all of it. So the processor does the hearing. -Gpu on changes that." }
        elseif ($mb -ge 6000) { Say 'Speech recognition'; $card = Ask-Yes 'Hear with your NVIDIA card? More accurate, about 1.3 GB more to download and 2.5 GB of its memory' }
    }
    if (-not (Test-Path "$env:SystemRoot\System32\msvcp140_1.dll")) {        # speech recognition is built with it, and a new Windows does not have it
        Say "Microsoft's Visual C++ runtime: speech recognition needs it"
        Get-Program 'Microsoft.VCRedist.2015+.x64' "Microsoft's Visual C++ runtime"
        if (-not (Test-Path "$env:SystemRoot\System32\msvcp140_1.dll")) { Warn 'Not there yet. If the check at the end cannot load speech recognition, install https://aka.ms/vs/17/release/vc_redist.x64.exe' }
    }
}

# ---- and now everything that takes time ----
Say 'Python packages. The first time that is a few hundred MB, so it takes some minutes'
if (-not (Install-Packages @('-r', (Join-Path $Root 'requirements.txt')))) { Stop-Here $Why }
Note 'done'

if ($cua) {
    Say 'Cua Driver'
    $their = $env:CUA_DRIVER_RS_VERSION
    if (-not $their) { $env:CUA_DRIVER_RS_VERSION = '0.85.0' }         # the one this version was tested with: a newer one may do things another way overnight
    Start-Theirs 'cua-driver' 'https://cua.ai/driver/install.ps1' 'https://cua.ai/docs/cua-driver' @('-NoAutoStart', '-NoConnect', '-NoTest')         # TerpPilot starts it when it needs it, and nobody said yes to adding it to Claude Code, Codex and Cursor
    if (-not $their) { Remove-Item Env:CUA_DRIVER_RS_VERSION -ErrorAction SilentlyContinue }
    if (-not $their -and -not $script:Blocked -and -not (Test-Path -LiteralPath $driver)) {
        Note 'That version is not to be had. Trying the newest one'
        Start-Theirs 'cua-driver' 'https://cua.ai/driver/install.ps1' 'https://cua.ai/docs/cua-driver' @('-NoAutoStart', '-NoConnect', '-NoTest')
    }
    if (Test-Path -LiteralPath $driver) {
        Note 'done. By its own defaults it sends Cua anonymous usage counts, never what is on your screen. To stop that: cua-driver telemetry disable'
    }
    else { Warn "It is not there yet. $Page" }
}

# Its window. Straight from Electron's own releases, checked against the list next to it. ELECTRON_MIRROR is another place to get it from, as with npm
$electron = Join-Path $Root 'src\shell\node_modules\electron'
$want = "$((Get-Content -LiteralPath (Join-Path $Root 'src\shell\package.json') -Raw | ConvertFrom-Json).devDependencies.electron)".TrimStart('^', '~')
$have = if (Test-Path -LiteralPath "$electron\dist\electron.exe") { "$(Get-Content -LiteralPath "$electron\dist\version" -ErrorAction SilentlyContinue)".Trim().TrimStart('v') }
if ($have -ne $want) {          # an update may ask for a newer one, for its security fixes
    Say 'The window (Electron, about 160 MB)'
    $name = "electron-v$want-win32-x64.zip"
    $from = "$(if ($env:ELECTRON_MIRROR) { $env:ELECTRON_MIRROR.TrimEnd('/') } else { 'https://github.com/electron/electron/releases/download' })/v$want"
    Remove-Item -LiteralPath "$electron\new" -Recurse -Force -ErrorAction SilentlyContinue
    $null = New-Item -ItemType Directory -Force "$electron\new"
    try {
        if ((Get-File "$from/SHASUMS256.txt" "$electron\new\sums.txt") -and (Get-File "$from/$name" "$electron\new\it.zip")) {
            $sum = (Get-FileHash -LiteralPath "$electron\new\it.zip" -Algorithm SHA256).Hash
            if (-not (Select-String -LiteralPath "$electron\new\sums.txt" -SimpleMatch "$sum *$name" -Quiet)) { throw 'What came is not what Electron published. Run this again.' }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory("$electron\new\it.zip", "$electron\new\dist")
            if (Test-Path -LiteralPath "$electron\dist") { Remove-Item -LiteralPath "$electron\dist" -Recurse -Force -ErrorAction Stop }
            Move-Item -LiteralPath "$electron\new\dist" "$electron\dist" -ErrorAction Stop
        }
    }
    catch { Warn "$($_.Exception.Message)" }
    Remove-Item -LiteralPath "$electron\new" -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath "$electron\dist\electron.exe") { Note 'done' }
    else { Note 'Not there. TerpPilot opens in Edge instead: it works, but without drawing on the screen. install.cmd -Keep tries again.' }
}

# What came along and nobody here loads, about 70 MB: the windows' own menus in 50 languages, and OpenCV's reader for video files. If one stays, that is no harm
Get-ChildItem -LiteralPath "$electron\dist\locales" -Filter '*.pak' -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'en-US.pak' } | Remove-Item -Force -ErrorAction SilentlyContinue
Get-ChildItem -LiteralPath (Join-Path $Venv 'Lib\site-packages\cv2') -Filter 'opencv_videoio_ffmpeg*.dll' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
try { & $Py -m compileall -q -x node_modules (Join-Path $Root 'src') 2>&1 | Out-Null } catch {}           # or the first start does it, while he waits

$env:CODEX_NON_INTERACTIVE = '1'        # or its installer asks whether to start Codex right away
foreach ($who in $get) {
    $p = $plans[$who]; $pack = $p.pack
    Say $p.app
    if ($p.easy) { & $p.with @pack | Out-Host; Update-Path }
    if ("$(& $Py $accounts $who)" -ne 'missing') { Note 'done'; continue }
    if ($p.easy -and -not (Ask-Yes "That did not work. Run its official installer, $($p.from), instead?")) { continue }
    Start-Theirs $who $p.from $p.page
    Update-Path
    if ("$(& $Py $accounts $who)" -eq 'missing') { Warn "It is not there yet. $Page" } else { Note 'done' }
}

if ($uses -contains 'ears') {
    if ($card -and -not (Test-Path -LiteralPath (Join-Path $Venv 'Lib\site-packages\nvidia'))) {
        Say 'Libraries for speech recognition on your NVIDIA card (about 1.3 GB)'
        $card = Install-Packages @('nvidia-cublas-cu12', 'nvidia-cudnn-cu12>=9,<10')
        if ($card) { Note 'done' } else { Warn $Why; Note 'Until then the processor does the hearing. install.cmd -Keep -Gpu on tries again.' }
    }
    Say 'Speech recognition models (from Hugging Face)'
    $more = @(if ($Gpu -ne 'auto') { '--device' })          # said outright, so it goes into the settings too
    & $Py $configure --ears $(if ($card) { 'gpu' } else { 'cpu' }) @more
}

# ---- signing in, and the icon ----
$start = Join-Path $Root 'src\start.py'
if (-not $Yes) {        # with -Yes nobody is there to do it. The app itself asks then, with a button
    foreach ($who in 'claude', 'chatgpt') {
        if ($uses -notcontains $who -or "$(& $Py $accounts $who)" -notin 'out', 'key') { continue }
        Say "Your $($plans[$who].name) account"
        if (Ask-Yes "Sign in to $($plans[$who].name) now? It opens your browser, and only $($plans[$who].app) sees the sign-in") { & $Py $accounts $who --sign-in }
    }
    if (-not $Keep -and -not $Shortcut) { Write-Host ''; $Shortcut = Ask-Yes 'Put TerpPilot on your desktop?' }
}
if ($Shortcut) {
    try {
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'TerpPilot.lnk'))
        $link.TargetPath = Join-Path $Venv 'Scripts\pythonw.exe'
        $link.Arguments = '-E "' + $start + '"'         # not what another Python has set for all of them
        $link.WorkingDirectory = $Root
        $link.IconLocation = Join-Path $Root 'src\terppilot.ico'
        $link.Save()
    }
    catch { Warn 'The icon could not be put on your desktop. start.cmd in this folder starts TerpPilot too.' }
}

Say 'Health check'
& $Py (Join-Path $Root 'src\doctor.py')
$ok = $LASTEXITCODE         # 0 all there, 2 only a sign-in is missing
Write-Host ''
if ($ok -eq 0) { Write-Host '  Ready. Start it with the icon or start.cmd, then press Ctrl+Alt+L and talk.' -ForegroundColor Green }
elseif ($ok -eq 2) { Write-Host '  Ready, except for signing in. Start it with the icon or start.cmd, and click Sign in.' -ForegroundColor Green }
else {
    Write-Host '  Almost. Do what stands behind FIX above. It can be repeated as often as you like.' -ForegroundColor Yellow
    Write-Host '  Stuck? This makes a short report without private things, for asking: .venv\Scripts\python src\doctor.py --report' -ForegroundColor Yellow
}
if ($ok -in 0, 2 -and -not $Yes -and -not $Keep) { Write-Host ''; if (Ask-Yes 'Start it now?') { Start-Process (Join-Path $Venv 'Scripts\pythonw.exe') "`"$start`"" -WorkingDirectory $Root } }
Write-Host ''
if ($ok -notin 0, 2) { exit 1 }
exit 0
