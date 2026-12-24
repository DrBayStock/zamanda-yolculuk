<div align="center">

<img src="simge.png" width="96" alt="">

# Time Travel

### With Time Travel, introduce your 21st-century system to the 20th century: the year 1992.

**New-generation system, old-generation look.**

A brand-new desktop for Linux in the style of Windows 3.1, built from scratch.

**English** · [Türkçe](OKUBENI.md)

![License](https://img.shields.io/badge/license-GPL--3.0-000080)
![Version](https://img.shields.io/badge/version-1.17-008080)
![Tested on](https://img.shields.io/badge/tested%20on-Fedora%2045-808080)

![Time Travel with programs open](resim/programlar-en.png)

</div>

## 1992 is back. This time it has Wi-Fi.

**No start button. No taskbar. No notifications jumping out of the corner.**
Just grey windows, navy title bars, pixel icons and programs that wait quietly.
Underneath, it is a computer from today.

## A familiar desktop, a computer from today

![Desktop](resim/masaustu-en.png)

Main, Accessories, Games and Control Panel sit on the desktop as program groups.
The programs already installed on your computer show up here too, with their own icons.

| Left over from 1992 | Arrived from today |
|---|---|
| Program groups | Wayland, with XWayland for X11 programs |
| File Manager with drive letters | USB sticks, phones, network shares |
| Control Panel | Wi-Fi, Bluetooth, VPN, second display |
| Hourglass and beeps | Flatpak and system updates |
| A password box | Lock screen, tray icons, multiple desktops |

## Programs included

- **Write:** opens and saves Word documents, exports PDF
- **Paint:** a drawing program with layers
- **File Manager, Terminal, Notes, Calendar, Clock, Calculator**
- **Music Player, Video Player, Internet Radio, Sound Recorder**
- **Screenshot:** pictures and video
- **Backup, Disk Manager, Updates**

## And, of course, games

![Solitaire, Minesweeper, Snake and Piano](resim/oyunlar-en.png)

Solitaire. Minesweeper. Snake. Even a piano. For lunch breaks that never end.

## There was no dark mode in 1992. There is now.

![Dark colors](resim/renkler-en.png)

Window interiors, title bars, buttons, folders and scroll bars each have their own color.
You can even give every program a different one.

## 71 languages

On the first start a welcome screen asks for your language (your computer's language is preselected). It appears once; you can open it again from Control Panel, Language.

**All 71 languages are complete:** Turkish, English, German, French, Spanish, Portuguese, Italian, Dutch, Polish, Russian, Ukrainian, Azerbaijani, Swedish, Norwegian, Danish, Finnish, Estonian, Czech, Slovak, Hungarian, Romanian, Croatian, Bosnian, Serbian, Slovenian, Macedonian, Bulgarian, Greek, Lithuanian, Latvian, Catalan, Galician, Afrikaans, Uzbek, Kazakh, Kyrgyz, Persian, Hebrew, Belarusian, Icelandic, Basque, Welsh, Irish, Swahili, Hindi, Urdu, Marathi, Nepali, Georgian, Armenian, Mongolian, Bengali, Gujarati, Punjabi, Tamil, Telugu, Malayalam, Sinhala, Thai, Lao, Khmer, Amharic, Zulu, Vietnamese, Filipino, Indonesian, Malay, Arabic, Chinese, Japanese and Korean.

Native speakers have not checked the translations yet, so corrections are welcome.

---

> Tested only on **Fedora 45**. It may work on other distributions, but that is untested. Back up your files before
> installing and keep your current desktop (KDE, GNOME…).

It is a desktop, not an operating system: it installs on top of your Linux and can be removed again. Run it in two ways:

- **As its own session:** choose "Time Travel" on the login screen.
- **Inside a window:** from the application menu while KDE or GNOME is running.

It does not touch your KDE or GNOME settings.

## Install and update

    git clone https://github.com/DrBayStock/zamanda-yolculuk-time-travel
    cd zamanda-yolculuk-time-travel
    bash kur.sh

The script installs missing packages, copies the program to `/opt/zamanda-yolculuk` and adds the session to the
login screen. It asks for your password. Log out, then pick "Time Travel" from the session list.
To update, run `kur.sh` of the new version.

**Tested only on Fedora.** The script also contains commands for Debian/Ubuntu/Mint, Arch/Manjaro and openSUSE,
but they have not been tried on a real computer. If you try one, please open an issue and tell how it went.

To remove it:

    zamanda-yolculuk remove

## If something goes wrong

1. Press Ctrl+Alt+Delete and choose to log out.
2. If that fails: Ctrl+Alt+F3, sign in, then run `loginctl terminate-user $USER`
3. Choose your old desktop on the login screen. The log is `~/.local/share/zamanda-yolculuk/oturum.log`.
   Remove personal details before you share it.

## Known issues

- Programs that draw their own title bar keep their own colors.
- KWallet may ask for its password if the login screen does not pass it on.
- Disk Manager can format disks, and formatting cannot be undone.

## License

GPL-3.0, see `LICENSE`. The fonts (Pixelify Sans, DM Mono: SIL Open Font License) and xterm.js (MIT) keep their
own licenses, found in their folders.

This project is not affiliated with Microsoft. Windows is a trademark of Microsoft. The icons and sounds were made
for this project, no Microsoft files are used.
