# ============================================================
# Cherry SPC PC Cloud — Zero-Dependency Local Server + Edge App Window
# Works on any Windows 10/11 PC without Python or Node installed.
# ============================================================

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Pick a free localhost port
$tcp = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 0)
$tcp.Start()
$Port = $tcp.LocalEndpoint.Port
$tcp.Stop()

$Prefix = "http://127.0.0.1:$Port/"
$Listener = New-Object System.Net.HttpListener
$Listener.Prefixes.Add($Prefix)
$Listener.Start()

$MimeTypes = @{
    ".html" = "text/html; charset=utf-8"
    ".css"  = "text/css; charset=utf-8"
    ".js"   = "application/javascript; charset=utf-8"
    ".json" = "application/json; charset=utf-8"
    ".png"  = "image/png"
    ".jpg"  = "image/jpeg"
    ".svg"  = "image/svg+xml"
    ".ico"  = "image/x-icon"
    ".txt"  = "text/plain; charset=utf-8"
}

# Launch Microsoft Edge in sleek desktop App Window mode
$EdgePaths = @(
    "$env:ProgramFiles (x86)\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "$env:LocalAppData\Microsoft\Edge\Application\msedge.exe"
)
$EdgeExe = $EdgePaths | Where-Object { Test-Path $_ } | Select-Object -First 1
$Url = "${Prefix}index.html"
$ProfileDir = Join-Path $env:TEMP "CherrySPC_PC_Cloud_Profile"

if ($EdgeExe) {
    $EdgeProc = Start-Process -FilePath $EdgeExe -ArgumentList @(
        "--app=$Url",
        "--user-data-dir=`"$ProfileDir`"",
        "--window-size=1360,860",
        "--class=CherrySPCPCCloud"
    ) -PassThru
} else {
    Start-Process $Url
    $EdgeProc = $null
}

# Serve static files until the app window exits (or listener stops)
try {
    $AsyncCtx = $Listener.BeginGetContext($null, $null)
    while ($Listener.IsListening) {
        if ($AsyncCtx.AsyncWaitHandle.WaitOne(500)) {
            $Ctx = $Listener.EndGetContext($AsyncCtx)
            $AsyncCtx = $Listener.BeginGetContext($null, $null)

            $RelPath = $Ctx.Request.Url.AbsolutePath.TrimStart('/')
            if ([string]::IsNullOrWhiteSpace($RelPath)) { $RelPath = "index.html" }
            $RelPath = [System.Uri]::UnescapeDataString($RelPath).Replace('/', '\')
            $FullPath = Join-Path $RootDir $RelPath

            if ((Test-Path $FullPath) -and -not (Get-Item $FullPath).PSIsContainer) {
                $Ext = [System.IO.Path]::GetExtension($FullPath).ToLowerInvariant()
                $Mime = if ($MimeTypes.ContainsKey($Ext)) { $MimeTypes[$Ext] } else { "application/octet-stream" }
                $Bytes = [System.IO.File]::ReadAllBytes($FullPath)
                $Ctx.Response.ContentType = $Mime
                $Ctx.Response.ContentLength64 = $Bytes.Length
                $Ctx.Response.Headers.Add("Cache-Control", "no-cache")
                $Ctx.Response.OutputStream.Write($Bytes, 0, $Bytes.Length)
            } else {
                $Ctx.Response.StatusCode = 404
            }
            $Ctx.Response.OutputStream.Close()
        }
        if ($EdgeProc -and $EdgeProc.HasExited) {
            Start-Sleep -Seconds 2
            break
        }
    }
} finally {
    if ($Listener.IsListening) { $Listener.Stop() }
    $Listener.Close()
}
