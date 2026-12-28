# A mod loads only from Mods\<name of its .uplugin>; the game and ModDB archives often use other folder names, so such maps never appear. This puts them right.
# Мод работает, только если лежит в Mods\ИмяМода, где ИмяМода = имя файла .uplugin (такие пути зашиты в его pak).
# Игра же копирует моды Workshop в папку с названием из мастерской, а архивы ModDB распаковывают в папки с любыми именами - такие моды не видны.
param(
    [string]$Mods = (Join-Path $PSScriptRoot 'HelloNeighbor\Mods'),
    [string]$Workshop = (Join-Path $PSScriptRoot '..\..\workshop\content\521890')
)
$ErrorActionPreference = 'Stop'
$langs = @([Globalization.CultureInfo]::CurrentUICulture.Name, [Globalization.CultureInfo]::CurrentCulture.Name) + @((Get-ItemProperty 'HKCU:\Control Panel\International\User Profile' -Name Languages -ErrorAction SilentlyContinue).Languages)
$ru = [bool]($langs -match '^(ru|uk|be|kk)\b')
function T($russian, $english) { if ($ru) { $russian } else { $english } }
if (-not (Test-Path -LiteralPath $Mods)) { Write-Host (T "Не найдена папка $Mods" "Folder not found: $Mods"); exit 1 }
if (Get-Process -Name 'HelloNeighbor-Win64-Shipping' -ErrorAction SilentlyContinue) { Write-Host (T 'Сначала закройте игру.' 'Close the game first.'); exit 1 }
$Mods = (Get-Item -LiteralPath $Mods).FullName; $aside = Join-Path (Split-Path $Mods) 'Mods_extra'; $script:n = 0

function Get-Plugins($root) { Get-ChildItem -LiteralPath $root -Recurse -Filter '*.uplugin' -File | Where-Object { $_.Extension -eq '.uplugin' -and $_.DirectoryName -ne $root } }
function Copy-Newer($from, $to) {   # докладывает недостающее и обновляет устаревшее
    foreach ($f in Get-ChildItem -LiteralPath $from -Recurse -File) {
        $t = Join-Path $to $f.FullName.Substring($from.Length + 1); $old = Get-Item -LiteralPath $t -ErrorAction SilentlyContinue
        if ($old -and ($old.Length -eq $f.Length -or $old.LastWriteTime -gt $f.LastWriteTime)) { continue }
        New-Item -ItemType Directory -Force -Path (Split-Path $t) | Out-Null; Copy-Item -LiteralPath $f.FullName -Destination $t -Force
    }
}
function Test-Extra($dir, $good) {   # всё содержимое dir уже есть в good
    foreach ($f in Get-ChildItem -LiteralPath $dir -Recurse -File) {
        $t = Get-Item -LiteralPath (Join-Path $good $f.FullName.Substring($dir.Length + 1)) -ErrorAction SilentlyContinue
        if (-not $t -or $t.Length -ne $f.Length) { return $false }
    }
    return $true
}

# 1. ModDB и всё, что распаковано не туда
foreach ($u in @(Get-Plugins $Mods)) {
    $good = Join-Path $Mods $u.BaseName; $from = $u.DirectoryName
    if ($from -eq $good -or (Test-Path -LiteralPath $good)) { continue }
    if (-not (Get-ChildItem -LiteralPath $from -Recurse -Filter '*.pak' -File | Select-Object -First 1)) { continue }
    Move-Item -LiteralPath $from -Destination $good; Write-Host "$(T 'Папка переименована' 'Folder renamed'): $($from.Substring($Mods.Length + 1)) -> $($u.BaseName)"; $script:n++
}
# 2. подписки Workshop: полная копия под правильным именем
$ws = @{}
if (Test-Path -LiteralPath $Workshop) {
    foreach ($u in @(Get-Plugins (Get-Item -LiteralPath $Workshop).FullName)) {
        $ws[$u.BaseName] = $true; $good = Join-Path $Mods $u.BaseName; $new = -not (Test-Path -LiteralPath (Join-Path $good $u.Name))
        Copy-Newer $u.DirectoryName $good; if ($new) { Write-Host "$(T 'Добавлен из Workshop' 'Added from the Workshop'): $($u.BaseName)"; $script:n++ }
    }
}
# 3. вторые копии того же мода мешают первой
foreach ($d in @(Get-ChildItem -LiteralPath $Mods -Directory)) {
    foreach ($p in @(Get-ChildItem -LiteralPath $d.FullName -Recurse -Filter '*.pak' -File)) {
        $x = $p.BaseName; $good = Join-Path $Mods $x
        if ($d.Name -eq $x -or -not (Test-Path -LiteralPath (Join-Path $good "$x.uplugin"))) { continue }
        if (Test-Extra $d.FullName $good) { Remove-Item -LiteralPath $d.FullName -Recurse -Force }   # точная копия
        else { New-Item -ItemType Directory -Force -Path $aside | Out-Null; Move-Item -LiteralPath $d.FullName -Destination (Join-Path $aside ($d.Name + (Get-Date -Format ' yyyy-MM-dd HH-mm-ss'))) }
        if ($ws[$x]) { New-Item -ItemType File -Path $d.FullName | Out-Null }   # заглушка: иначе игра при запуске создаст папку снова
        Write-Host "$(T 'Убрана вторая копия' 'Second copy removed'): $($d.Name)"; $script:n++; break
    }
}
Write-Host "$(T 'Папки модов проверены. Изменений' 'Mod folders checked. Changes'): $($script:n)"
