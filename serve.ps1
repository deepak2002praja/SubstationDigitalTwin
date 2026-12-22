# Tiny local web server for the twin (no Python/Node needed). Usage: right-click > Run with PowerShell, or run serve.bat
param([int]$Port = 8080)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$mime = @{".html"="text/html; charset=utf-8";".js"="application/javascript";".json"="application/json";".css"="text/css";".png"="image/png";".jpg"="image/jpeg";".svg"="image/svg+xml";".txt"="text/plain"}
$l = New-Object System.Net.HttpListener; $l.Prefixes.Add("http://localhost:$Port/"); $l.Start()
Write-Host "Substation digital twin running at http://localhost:$Port/  (close this window to stop)"
Start-Process "http://localhost:$Port/"
while ($l.IsListening) {
  $c = $l.GetContext(); $p = [Uri]::UnescapeDataString($c.Request.Url.AbsolutePath.TrimStart('/')); if ($p -eq "") { $p = "index.html" }
  $f = [IO.Path]::GetFullPath((Join-Path $root $p))
  if ($f.StartsWith($root) -and (Test-Path $f -PathType Leaf)) {
    $b = [IO.File]::ReadAllBytes($f); $e = [IO.Path]::GetExtension($f).ToLower()
    $c.Response.ContentType = $(if ($mime.ContainsKey($e)) { $mime[$e] } else { "application/octet-stream" })
    $c.Response.ContentLength64 = $b.Length; $c.Response.OutputStream.Write($b, 0, $b.Length)
  } else { $c.Response.StatusCode = 404 }
  $c.Response.Close()
}
