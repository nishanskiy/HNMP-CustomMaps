Tools that make the two files in `data`. They need the multiplayer mod's own files, which are not here.

- `patch.py <unpacked mod pak> <out>`: changes four blueprints (menu, pause menu, game state, game mode)
- `fixdll.py <original dxgi.dll> <out>`: frees the actor lists the library forgets about
- `mkdelta.py <out.patch> <new file> <old files>`: writes only the difference
- `pak.py`, `ua.py`, `kis.py`: read Unreal 4.20 paks, assets and blueprint code

`setup.ps1` puts the differences back together on the player's PC and checks the result by SHA-256.
