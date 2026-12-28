# Custom maps + memory leak fix for the Hello Neighbor multiplayer mod. By nisha.
# Contains none of the mod's files: it reads the ones already installed on this PC, checks that they are the known version and adds our changes (data\*.patch).
param([string]$Game, [switch]$Uninstall, [switch]$NoPause)
$ErrorActionPreference = 'Stop'
$langs = @([Globalization.CultureInfo]::CurrentUICulture.Name, [Globalization.CultureInfo]::CurrentCulture.Name) + @((Get-ItemProperty 'HKCU:\Control Panel\International\User Profile' -Name Languages -ErrorAction SilentlyContinue).Languages)
$ru = [bool]($langs -match '^(ru|uk|be|kk)\b')
function T($russian, $english) { if ($ru) { $russian } else { $english } }
function Stop-Setup($text) { throw [InvalidOperationException]$text }

# SHA-256 of everything this was made and tested for
$Known = @{
    ModFiles = '13bf4acc0bd2033bf2e9c04c2fbeaf905c29b418e078876209565465bc357bc0'   # the 4 blueprints below, one after another
    MapsPak  = 'e6939aedcfd64baca6a54d6e5feb9c97a71e287e458dd411c2c7d4233c275176'
    Exe      = 'acf4fc4f5a3e366f11229d0206ea8b3c82193673f446aa15f584870dd5dee536'
    Dll      = 'a2891dddbf64b63b9ec0bc5c2853b68b9e6c6a4b5285f8333d9bbc89212d7a55'
    DllFixed = '6a2bcbb6c020fb4db9ee1e31899d8abf7aa2b5c127f8b96c6373ca470acedcb8'
}
$ModFiles = 'Content/BP_GameMode.uasset', 'Content/BP_GameState.uasset', 'Content/UMG/Menus/BPW_MenuPause.uasset', 'Content/UMG/Start/BPW_StartGame.uasset'
$PakName = 'z_HelloNeighborMultiplayer_CustomMaps_1_P.pak'

Add-Type -TypeDefinition @'
using System; using System.Collections.Generic; using System.IO; using System.IO.Compression; using System.Security.Cryptography; using System.Text;
public static class HnSetup {
    public static string Hash(byte[] b) { using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(b)).Replace("-", "").ToLowerInvariant(); }
    // patch = deflated records: bytes of ours, then a range to copy from the original
    public static byte[] Patch(byte[] old, byte[] patch) {
        var o = new MemoryStream();
        using (var r = new BinaryReader(new DeflateStream(new MemoryStream(patch), CompressionMode.Decompress))) {
            while (true) {
                byte[] head = r.ReadBytes(12); if (head.Length == 0) break; if (head.Length != 12) throw new InvalidDataException("patch");
                int own = BitConverter.ToInt32(head, 0), at = BitConverter.ToInt32(head, 4), len = BitConverter.ToInt32(head, 8);
                byte[] b = r.ReadBytes(own); if (b.Length != own || at < 0 || len < 0 || (long)at + len > old.Length) throw new InvalidDataException("patch");
                o.Write(b, 0, own); o.Write(old, at, len);
            }
        }
        return o.ToArray();
    }
    static string Str(BinaryReader r) {
        int n = r.ReadInt32(); if (Math.Abs((long)n) > 65536) throw new InvalidDataException("pak");
        return n < 0 ? Encoding.Unicode.GetString(r.ReadBytes(-2 * n)).TrimEnd('\0') : Encoding.ASCII.GetString(r.ReadBytes(n)).TrimEnd('\0');
    }
    // the wanted files of an Unreal pak (version 3-7, plain or zlib) one after another; null when it does not have them all
    public static byte[] Read(string path, string[] want) {
        using (var f = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) using (var r = new BinaryReader(f)) {
            if (f.Length < 44) return null; f.Position = f.Length - 44;
            if (r.ReadUInt32() != 0x5A6F12E1) return null; int ver = r.ReadInt32(); long index = r.ReadInt64(); if (ver < 3 || ver > 7 || index < 0 || index >= f.Length) return null;
            f.Position = index; string mount = Str(r).Replace("../../../HelloNeighbor/", ""); int count = r.ReadInt32(); var found = new Dictionary<string, object[]>(StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < count; i++) {
                string name = mount + Str(r); long at = r.ReadInt64(); r.ReadInt64(); long size = r.ReadInt64(); int method = r.ReadInt32(); r.ReadBytes(20); var blocks = new List<long>();
                if (method != 0) { int n = r.ReadInt32(); for (int k = 0; k < 2 * n; k++) blocks.Add(r.ReadInt64()); }
                bool enc = r.ReadByte() != 0; r.ReadInt32(); found[name] = new object[] { at, size, method, blocks, enc };
            }
            var o = new MemoryStream();
            foreach (string w in want) {
                object[] e; if (!found.TryGetValue(w, out e) || (bool)e[4]) return null; long at = (long)e[0], size = (long)e[1], before = o.Length; var blocks = (List<long>)e[3];
                if ((int)e[2] == 0) { f.Position = at + 53; byte[] b = r.ReadBytes((int)size); o.Write(b, 0, b.Length); }
                else for (int k = 0; k < blocks.Count; k += 2) {
                    f.Position = blocks[k] + (ver >= 5 ? at : 0) + 2; byte[] b = r.ReadBytes((int)(blocks[k + 1] - blocks[k]) - 2);   // 2 = zlib header
                    using (var z = new DeflateStream(new MemoryStream(b), CompressionMode.Decompress)) z.CopyTo(o);
                }
                if (o.Length - before != size) return null;
            }
            return o.ToArray();
        }
    }
}
'@

function Find-Game {
    $places = @($Game, $PSScriptRoot, (Split-Path $PSScriptRoot)) | Where-Object { $_ }
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -Name SteamPath -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
        $places += "$steam\steamapps\common\Hello Neighbor"; $list = "$steam\steamapps\libraryfolders.vdf"
        if (Test-Path -LiteralPath $list) { foreach ($m in [regex]::Matches([IO.File]::ReadAllText($list), '"path"\s+"([^"]+)"')) { $places += ($m.Groups[1].Value -replace '\\\\', '\') + '\steamapps\common\Hello Neighbor' } }
    }
    foreach ($p in $places) { if (Test-Path -LiteralPath (Join-Path $p 'HelloNeighbor\Binaries\Win64\HelloNeighbor-Win64-Shipping.exe')) { return (Get-Item -LiteralPath $p).FullName } }
    Stop-Setup (T 'Не нашёл папку Hello Neighbor. Положи эту папку внутрь папки с игрой и запусти ещё раз.' 'Hello Neighbor was not found. Put this folder inside the game folder and run it again.')
}
# write next to the target first, so that a full disk or a power cut cannot leave half a file
function Write-Safe($path, [byte[]]$bytes) { [IO.File]::WriteAllBytes("$path.new", $bytes); if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }; Move-Item -LiteralPath "$path.new" -Destination $path }

$code = 0
try {
    $root = Find-Game; Write-Host (T "Игра: $root" "Game: $root")
    if (Get-Process -Name 'HelloNeighbor-Win64-Shipping' -ErrorAction SilentlyContinue) { Stop-Setup (T 'Сначала закрой игру.' 'Close the game first.') }
    $paks = Join-Path $root 'HelloNeighbor\Content\Paks'; $pak = Join-Path $paks $PakName
    $bin = Join-Path $root 'HelloNeighbor\Binaries\Win64'; $dll = Join-Path $bin 'dxgi.dll'; $keep = "$dll.original"

    if ($Uninstall) {
        if (Test-Path -LiteralPath $pak) { Remove-Item -LiteralPath $pak -Force; Write-Host (T 'Карты: убраны.' 'Custom maps: removed.') }
        # only undo our own file: the player may have installed a newer mod meanwhile
        if ((Test-Path -LiteralPath $keep) -and (Test-Path -LiteralPath $dll) -and [HnSetup]::Hash([IO.File]::ReadAllBytes($dll)) -eq $Known.DllFixed) { Write-Safe $dll ([IO.File]::ReadAllBytes($keep)); Remove-Item -LiteralPath $keep -Force; Write-Host (T 'dxgi.dll: вернул оригинал.' 'dxgi.dll: original restored.') }
        Write-Host (T 'Готово. Сам мультиплеер-мод не тронут.' 'Done. The multiplayer mod itself is untouched.')
    }
    else {
        # 1. custom maps and menu fixes: a separate file, the mod's own pak is only read
        $source = $null; $similar = $false
        foreach ($f in Get-ChildItem -LiteralPath $paks -Filter '*.pak' -File | Where-Object Name -ne $PakName) {
            $b = $null; try { $b = [HnSetup]::Read($f.FullName, $ModFiles) } catch { }   # some other mod's file that we cannot read
            if (-not $b) { continue }
            $similar = $true; if ([HnSetup]::Hash($b) -eq $Known.ModFiles) { $source = $b; break }
        }
        if (-not $source) {
            if ($similar) { Stop-Setup (T 'У тебя другая версия мультиплеер-мода. Ничего не менял: подожди обновления установщика.' 'You have another version of the multiplayer mod. Nothing was changed: wait for an update of this installer.') }
            Stop-Setup (T 'Сначала установи мультиплеер-мод: в Content\Paks его файла нет.' 'Install the multiplayer mod first: its file is not in Content\Paks.')
        }
        $new = [HnSetup]::Patch($source, [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'data\maps.patch')))
        if ([HnSetup]::Hash($new) -ne $Known.MapsPak) { Stop-Setup (T 'Файлы установщика повреждены, скачай его заново.' 'The installer files are damaged, download it again.') }
        Write-Safe $pak $new; Write-Host (T 'Карты и меню: установлены.' 'Custom maps and menu: installed.')

        # 2. memory leak: changes the mod's dxgi.dll, the original stays next to it
        $have = if (Test-Path -LiteralPath $dll) { [HnSetup]::Hash([IO.File]::ReadAllBytes($dll)) }
        if ($have -eq $Known.DllFixed) { Write-Host (T 'Утечка памяти: уже исправлена.' 'Memory leak: already fixed.') }
        elseif ($have -ne $Known.Dll -or [HnSetup]::Hash([IO.File]::ReadAllBytes((Join-Path $bin 'HelloNeighbor-Win64-Shipping.exe'))) -ne $Known.Exe) {
            Write-Host (T 'Утечка памяти: пропускаю, другая версия dxgi.dll или игры. Остальное работает.' 'Memory leak: skipped, another version of dxgi.dll or of the game. The rest works.') -ForegroundColor Yellow }
        else {
            $old = [IO.File]::ReadAllBytes($dll); $new = [HnSetup]::Patch($old, [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'data\memory.patch')))
            if ([HnSetup]::Hash($new) -ne $Known.DllFixed) { Stop-Setup (T 'Файлы установщика повреждены, скачай его заново.' 'The installer files are damaged, download it again.') }
            [IO.File]::WriteAllBytes($keep, $old); Write-Safe $dll $new; Write-Host (T 'Утечка памяти: исправлена, оригинал сохранён как dxgi.dll.original.' 'Memory leak: fixed, the original is kept as dxgi.dll.original.')
        }
        # 3. Workshop and ModDB maps that the game put into folders where they do not load
        if (Test-Path -LiteralPath (Join-Path $root 'HelloNeighbor\Mods')) {
            Write-Host (T 'Проверяю папки с модами...' 'Checking the mod folders...')
            & (Join-Path $PSScriptRoot 'FixMods.ps1') -Mods (Join-Path $root 'HelloNeighbor\Mods') -Workshop (Join-Path $root '..\..\workshop\content\521890')
        }
        Write-Host (T 'Готово! У всех игроков должно стоять одно и то же.' 'Done! Every player needs the same setup.') -ForegroundColor Green
    }
}
catch { Write-Host $_.Exception.Message -ForegroundColor Red; $code = 1 }
if (-not $NoPause) { Read-Host (T 'Нажми Enter' 'Press Enter') | Out-Null }
exit $code
