# HNMP Custom Maps

**English** | [Русский](#русский)

Hey everyone! Have you heard of *Hello Neighbor Multiplayer* (HNMP)? You have? Great! I made a simple addon that makes playing custom maps with your friends much easier. If you know how HNMP works, just use the MAP slider to find the map you downloaded from ModDB or the Steam Workshop, and that's it!

There's a nice bonus too: if you picked a custom Neighbor from your mods, he will show up on these maps instead of the default one. Pretty cool, right?

I also found a serious memory leak that made the game eat more and more RAM and could end in a crash. It's fixed here, so you can play longer without worrying about your PC.

Have fun, and good luck not getting caught by the Neighbor! :)

![Map selection in the room menu](images/maps.png)

## How to install

1. Install the HNMP mod first, it is not included here
2. Press **Code > Download ZIP** and unpack it
3. Close the game and run **Install.cmd**

Windows may warn about an unknown publisher: press *More info > Run anyway*. If the game is not found, put the unpacked folder inside the `Hello Neighbor` folder and run it again.

**Every player** has to do this, and everyone needs the same maps and Neighbor mods.

## How to play

1. Want a custom Neighbor? The host picks him in the game's mods menu
2. MULTIPLAYER > CREATE GAME, choose the map in the MAP row (custom maps come after the 11 normal ones)
3. Press CREATE. Your friends join as usual

A map is missing? Run **Install.cmd** again, it fixes wrong mod folder names.

To remove the addon, run **Uninstall.cmd**.

## What else is fixed

- the broken pause menu friends saw after joining (English text and MMMMMM)
- doors opened before a friend joined are open for that friend too
- extra protection against host crashes

## Good to know

- It's still a work in progress, so you might run into a few bugs :( Open an issue and tell me the map, the Neighbor, and whether you were the host. I'll keep patching things up
- Some maps are not made for several players, so puzzles and cutscenes may not work for everyone
- A few maps keep their own Neighbor because they need him right at the start
- The installer adds one file to `Content\Paks`, changes 290 bytes in the mod's `dxgi.dll` (the original stays next to it as `dxgi.dll.original`) and sorts the folders in `Mods`: exact duplicates are deleted, other extras go to `Mods_extra`. If your version of HNMP is unknown, it changes nothing

## Credits

HNMP is made by Kesanderix, Kokosko, MegaM and others. This is a fan addon: they did not make or approve it, and none of their files are here.

Addon by [nisha](https://steamcommunity.com/profiles/76561199505724020)

---

# Русский

Всем привет! Знаете *Hello Neighbor Multiplayer* (HNMP)? Отлично! Я сделал простое дополнение, с которым играть на кастомных картах с друзьями намного легче. Если вы уже играли в HNMP, просто найдите в ползунке MAP карту, которую скачали с ModDB или из мастерской Steam, и всё!

Есть и приятный бонус: если вы выбрали модового соседа, на этих картах он появится вместо обычного. Круто, да?

Ещё я нашёл серьёзную утечку памяти: игра съедала всё больше оперативки и могла вылететь. Здесь это исправлено, так что можно играть дольше и не переживать за компьютер.

Приятной игры, и не попадайтесь соседу! :)

## Как установить

1. Сначала поставьте сам мод HNMP, здесь его нет
2. Нажмите **Code > Download ZIP** и распакуйте
3. Закройте игру и запустите **Install.cmd**

Windows может предупредить о неизвестном издателе: нажмите *Подробнее > Выполнить в любом случае*. Если игра не нашлась, положите распакованную папку внутрь папки `Hello Neighbor` и запустите ещё раз.

Сделать это нужно **каждому игроку**, карты и моды соседа у всех должны быть одинаковые.

## Как играть

1. Нужен модовый сосед? Хост выбирает его в меню модов игры
2. MULTIPLAYER > CREATE GAME, карта выбирается в строке MAP (кастомные идут после 11 обычных)
3. Нажмите CREATE. Друзья заходят как обычно

Нет нужной карты? Запустите **Install.cmd** ещё раз, он исправит имена папок с модами.

Чтобы удалить дополнение, запустите **Uninstall.cmd**.

## Что ещё исправлено

- сломанное меню паузы у друзей (английский текст и MMMMMM)
- двери, открытые до входа друга, теперь открыты и у него
- дополнительная защита от вылетов хоста

## Полезно знать

- Мод ещё дорабатывается, так что баги возможны :( Напишите в Issues карту, соседа и были ли вы хостом. Буду исправлять
- Некоторые карты не рассчитаны на нескольких игроков: головоломки и кат-сцены могут сработать не у всех
- На нескольких картах остаётся их собственный сосед: он нужен им с самого начала
- Установщик добавляет один файл в `Content\Paks`, меняет 290 байт в `dxgi.dll` мода (оригинал остаётся рядом как `dxgi.dll.original`) и наводит порядок в папке `Mods`: точные копии удаляет, остальное лишнее переносит в `Mods_extra`. Если версия HNMP незнакомая, он ничего не меняет

## Авторы

HNMP сделали Kesanderix, Kokosko, MegaM и другие. Это фанатское дополнение: они его не делали и не одобряли, их файлов здесь нет.

Дополнение сделал [nisha](https://steamcommunity.com/profiles/76561199505724020)
