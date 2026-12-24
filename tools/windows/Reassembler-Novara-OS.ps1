<#
  Reassembler-Novara-OS.ps1 : reconstitue l'ISO Novara OS a partir des parties .partNN telechargees depuis GitHub.
  Utilisation : placez ce script, Novara-OS-Belgrade-amd64.iso.part00, .part01, ... et le fichier .sha256 dans le MEME dossier,
  puis double-cliquez sur Reassembler-Novara-OS.bat. Aucun droit administrateur requis. Rien d'autre n'est modifie.
#>
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$base = 'Novara-OS-Belgrade-amd64.iso'
$out  = Join-Path $PSScriptRoot $base

$parts = @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter "$base.part*" | Sort-Object Name)
if ($parts.Count -eq 0) { throw "Aucune partie '$base.partNN' trouvee dans $PSScriptRoot" }
# Les numeros doivent etre consecutifs : part00, part01, part02 ...
for ($i = 0; $i -lt $parts.Count; $i++) {
  $expected = '{0}.part{1:00}' -f $base, $i
  if ($parts[$i].Name -ne $expected) { throw "Partie manquante ou mal nommee : attendu $expected, trouve $($parts[$i].Name)" }
}
$need = ($parts | Measure-Object Length -Sum).Sum
$drive = Get-PSDrive -Name ($PSScriptRoot.Substring(0,1))
if ($drive.Free -lt $need) { throw ("Espace disque insuffisant : {0:N1} Go necessaires, {1:N1} Go libres" -f ($need/1GB), ($drive.Free/1GB)) }
if (Test-Path -LiteralPath $out) { Remove-Item -LiteralPath $out -Force }

Write-Host "Assemblage de $($parts.Count) parties ($([math]::Round($need/1GB,2)) Go)..."
$dst = [System.IO.File]::Open($out, 'Create', 'Write', 'None')
try {
  $buf = New-Object byte[] (8MB)
  $done = 0L
  foreach ($p in $parts) {
    $src = [System.IO.File]::OpenRead($p.FullName)
    try {
      while (($n = $src.Read($buf, 0, $buf.Length)) -gt 0) {
        $dst.Write($buf, 0, $n); $done += $n
        Write-Progress -Activity 'Assemblage de Novara OS' -Status $p.Name -PercentComplete ([int](100 * $done / $need))
      }
    } finally { $src.Dispose() }
  }
} finally { $dst.Dispose() }
Write-Progress -Activity 'Assemblage de Novara OS' -Completed

$shaFile = Join-Path $PSScriptRoot "$base.sha256"
if (-not (Test-Path -LiteralPath $shaFile)) {
  Remove-Item -LiteralPath $out -Force
  throw "Fichier $base.sha256 absent : verification impossible, ISO supprimee par prudence."
}
$expectedHash = ((Get-Content -LiteralPath $shaFile -TotalCount 1) -split '\s+')[0].ToLower()
Write-Host 'Verification de la somme SHA-256 (quelques minutes)...'
$actual = (Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expectedHash) {
  Remove-Item -LiteralPath $out -Force
  throw "SOMME DE CONTROLE INCORRECTE (attendu $expectedHash, obtenu $actual). ISO supprimee : retelechargez les parties."
}
Write-Host ''
Write-Host "OK : $out" -ForegroundColor Green
Write-Host "SHA-256 verifiee : $actual"
Write-Host 'Vous pouvez maintenant utiliser cette ISO (machine virtuelle, ou cle USB avec un outil comme Rufus en mode DD/ISO).'
