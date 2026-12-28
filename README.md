# Custom maps and memory fix for Hello Neighbor Multiplayer

**English** | [Русский](#русский)

An unofficial addon for the Hello Neighbor multiplayer mod. Pick a Workshop or ModDB map right in the room menu and play it with friends.

![Map selection in the room menu](images/maps.png)

**You need the multiplayer mod itself first.** It is not included here.

## What it does

- Maps from your installed mods are added to the MAP slider when you create a room, after the 11 normal ones
- A mod neighbor also works on maps that have their own neighbor
- Fixes a memory leak in the mod. On a very big map a friend's game was growing by about 1 GB per minute, now it stays almost flat
- Fixes the broken pause menu friends saw after joining (English text and MMMMMM)
- Doors opened before a friend joined are open for that friend too, even far away
- Extra protection against host crashes

## Install

1. Close the game
2. Press **Code > Download ZIP** and unpack it
3. Run **Install.cmd**

Windows may say "unknown publisher": press *More info > Run anyway*. All the code is here, you can read it.

If the game is not found, put the unpacked folder inside the `Hello Neighbor` folder and run it again.

**Every player** has to install it, and everyone needs the same maps and neighbor mods.

## Play

1. MULTIPLAYER > CREATE GAME
2. Choose the map in the MAP row
3. CREATE. Friends join as usual

If a map is missing from the list, run **Install.cmd** again: the game often puts mods into folders with the wrong name, and the installer fixes that.

## Remove

Run **Uninstall.cmd**. It removes the addon and puts the original `dxgi.dll` back.

## What it changes on your PC

- adds `z_HelloNeighborMultiplayer_CustomMaps_1_P.pak` to `HelloNeighbor\Content\Paks`
- changes 290 bytes in the mod's `dxgi.dll` and keeps the original next to it as `dxgi.dll.original`
- in `HelloNeighbor\Mods` copies or renames mod folders so that the game can load them, and deletes exact duplicates. Anything else that is in the way goes to `Mods_extra`

It checks the version first. If your version of the mod is unknown, it changes nothing.

## Known limits

- Some maps are not made for several players: puzzles and cutscenes may not work for everyone
- On a few maps the map's own neighbor stays, because the map needs it at the very start
- Small items moved far away before a friend joined can be a bit off for that friend
- I can't promise zero crashes. If you get one, open an issue with the map, the neighbor, and whether you were the host

## Credits

The multiplayer mod is made by its own authors (Kesanderix, Kokosko, MegaM and others). This is a fan addon: it is not made or approved by them, and there are none of their files here. The installer only adds my changes to the copy you already have.

Addon by [nisha](https://steamcommunity.com/profiles/76561199505724020)

---

# Русский

Неофициальное дополнение к мультиплеер-моду Hello Neighbor. Выбираешь карту из мастерской или с ModDB прямо в меню комнаты и играешь на ней с друзьями.

**Сначала нужен сам мультиплеер-мод.** Здесь его нет.

## Что делает

- Карты из твоих модов появляются в ползунке MAP при создании комнаты, после 11 обычных
- Модовый сосед работает и на картах, где есть свой сосед
- Исправляет утечку памяти в моде. На огромной карте игра друга разрасталась примерно на 1 ГБ в минуту, теперь почти не растёт
- Исправляет сломанное меню паузы у друзей (английский текст и MMMMMM)
- Двери, открытые до входа друга, открыты и у него, даже далеко
- Дополнительная защита от вылетов хоста

## Установка

1. Закрой игру
2. Нажми **Code > Download ZIP** и распакуй
3. Запусти **Install.cmd**

Windows может написать «неизвестный издатель»: нажми *Подробнее > Выполнить в любом случае*. Весь код лежит здесь, его можно прочитать.

Если игра не нашлась, положи распакованную папку внутрь папки `Hello Neighbor` и запусти ещё раз.

Ставить нужно **каждому игроку**, карты и моды соседа у всех должны быть одинаковые.

## Как играть

1. MULTIPLAYER > CREATE GAME
2. Выбери карту в строке MAP
3. CREATE. Друзья заходят как обычно

Если карты нет в списке, запусти **Install.cmd** ещё раз: игра часто кладёт моды в папки с неправильным именем, установщик это чинит.

## Удаление

Запусти **Uninstall.cmd**. Он уберёт дополнение и вернёт исходный `dxgi.dll`.

## Что меняется на компьютере

- в `HelloNeighbor\Content\Paks` добавляется `z_HelloNeighborMultiplayer_CustomMaps_1_P.pak`
- в `dxgi.dll` мода меняются 290 байт, исходный файл остаётся рядом как `dxgi.dll.original`
- в `HelloNeighbor\Mods` папки модов копируются или переименовываются, чтобы игра их увидела, а точные копии удаляются. Остальное лишнее переносится в `Mods_extra`

Сначала проверяется версия. Если версия мода незнакомая, ничего не меняется.

## Что может не работать

- Некоторые карты не рассчитаны на нескольких игроков: головоломки и кат-сцены могут сработать не у всех
- На нескольких картах остаётся их собственный сосед: он нужен карте с самого начала
- Мелкие предметы, сдвинутые далеко до входа друга, у него могут лежать чуть в стороне
- Полностью без вылетов не обещаю. Если вылетело, напиши в Issues карту, соседа и был ли ты хостом

## Авторы

Мультиплеер-мод сделали его авторы (Kesanderix, Kokosko, MegaM и другие). Это фанатское дополнение: они его не делали и не одобряли, их файлов здесь нет. Установщик только добавляет мои изменения в копию, которая уже стоит у тебя.

Дополнение сделал [nisha](https://steamcommunity.com/profiles/76561199505724020)
