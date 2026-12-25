# Haikyu!! Cross Team Match! - English patch (Nintendo 3DS)

Unofficial English fan translation of the Japan-only 3DS game *Haikyu!! Cross Team Match!* (title ID `0004000000187C00`).

**You need your own copy of the game.** This repository contains no ROM and no game files, only the differences, and it is useless without a dump of the original. Please don't ask for or share the game here.

## What is translated

- Main story, character conversations and choices
- Menus on both screens, tutorials, matches, results, items, skills, lineup, maps and diary
- Minigames: the RPG, Haikyu Fighter II and the novel

Still in Japanese: title logos, text drawn on shirts, banners and backgrounds, and 105 names in the staff list.

## Status

The translation was made with an AI assistant (Claude) and has not been proofread by a professional translator, so expect some mistakes.

It has been tested in an emulator through the prologue and the first in-game day, plus part of each minigame. Later days, the diary, the gallery and the credits are translated but not checked on screen. If you find cut-off text, Japanese text or a crash, open an issue with a photo.

## How to install

You need a 3DS with [Luma3DS](https://github.com/LumaTeam/Luma3DS), a PC with [Python](https://www.python.org/) 3.8 or newer, and a **decrypted** dump of your own game (`.3ds`, `.cci`, `.cxi` or `.cia`).

1. Dump your cartridge with GodMode9 and decrypt the dump ("Decrypt file").
2. Download this repository (Code > Download ZIP) and unzip it.
3. In that folder, run:

   ```
   python apply_patch.py path/to/your_dump.3ds
   ```

   It takes about a minute. Every file is checked before anything is written.
4. Copy the `luma` folder from `output` to the root of your SD card (about 40 MB).
5. Hold SELECT while turning the console on, enable **Enable game patching**, and save.
6. Start the game.

This works with the original cartridge, and the cartridge itself is never modified. To go back to Japanese, delete `/luma/titles/0004000000187C00` from the SD card.

If your copy is installed under a different title ID, add `--id YOURTITLEID`.

### Azahar emulator

Run the patcher as above. Then, from `output/luma/titles/0004000000187C00`, copy into Azahar's `load/mods/0004000000187C00` folder:

- `romfs` as it is
- `code.ips` into a new folder called `exefs`

## Español

Parche no oficial **al inglés** (no al español). Necesitas tu propio volcado descifrado del juego: ejecuta `python apply_patch.py tu_volcado.3ds`, copia la carpeta `luma` de `output` a la raíz de la SD y activa "Enable game patching" en Luma3DS.

## Legal

Non-commercial fan project, not affiliated with or endorsed by Bandai Namco, Shueisha, Haruichi Furudate or Nintendo. *Haikyu!!* and the game belong to their respective owners. Do not sell this patch or distribute pre-patched copies of the game.
