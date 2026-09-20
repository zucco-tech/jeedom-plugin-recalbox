# Recalbox plugin

Control and watch your [Recalbox](https://www.recalbox.com/) consoles from
Jeedom, without going through the Internet: everything happens over SSH on the
local network.

![Recalbox tile](../images/tuile.png)

*An arcade cabinet's tile on the dashboard: the selected game and its box
art, volume, menu music, the running Recalbox challenge and its podium,
achievements, the detected board, the buttons in their real colours, and the
measurements at the foot.*

- **What happens on the console**: the current system and game, its box art,
  genre, publisher, the emulator, the menu music, the frontend state, sleep —
  and the game actually being played, distinct from the one the frontend
  scrolls through.
- **The machine's state**: temperature, CPU load, memory, free space, uptime,
  Recalbox version, IP address, and what the Raspberry Pi says about its
  power supply.
- **The cabinet's hardware**: the board it recognises, gamepads and their
  battery level, the button LEDs in their real colours.
- **Competitions**: Recalbox challenges with the podium, and
  RetroAchievements.
- **What Jeedom can ask of it**: shut down, wake on LAN, reboot, quit the
  game, restart the frontend, launch Kodi, set the volume, drive the LEDs,
  launch a game — or a random one.
- **In real time**: Jeedom listens to EmulationStation's bus and knows as
  soon as a game starts or stops, without waiting for the next poll.

# Requirements

- A Recalbox 9.x. Version 8.x works as well; the differences are in a few
  system commands the plugin has fallbacks for.
- **SSH enabled on the console**: `NETWORK SETTINGS` menu in EmulationStation.
- The password of the console's `root` account: `recalboxroot` by default, or
  the one shown in that same menu if you changed it.

Dependencies (Python and paramiko) are installed by Jeedom from the plugin
page.

# Plugin configuration

Two settings, both already guessed by Jeedom. You only touch them if your
setup is unusual.

- **Order port**: the port the daemon listens on for Jeedom, on `127.0.0.1`
  only. Change it if that port is already taken.
- **Jeedom address as the consoles see it**: the relay placed on each console
  calls Jeedom over the network; a `127.0.0.1` address leads nowhere from a
  Recalbox. Fill it in if Jeedom runs in a container or behind a published
  port.

# Adding a console

Open the plugin page. If no console exists yet, **automatic detection** starts
on its own. It first asks the network over mDNS, then scans the local
addresses: a machine is kept if it opens SSH and its web manager introduces
itself as a Recalbox. Allow about ten seconds.

Tick the ones to add, enter the SSH password, and confirm.

The scan does most of the work: a Recalbox, as it ships, publishes nothing over
mDNS. You can also run **Scan the range** on a range other than the server's,
or create a console by hand with **Add**.

# Console settings

Four settings are enough:

| Setting | Purpose |
| --- | --- |
| Address | IP or network name of the console |
| Password | The `root` account's, stored encrypted |
| Poll every | Interval between two full polls, 10 s by default |
| Real-time events | Listens to the console's event bus |

**Test the connection** reports what the plugin finds at the other end:
Recalbox version, presence of the event bus, of a way to call Jeedom back, and
of the clean shutdown tool.

The **advanced settings** hold what you hardly ever touch: SSH port, user,
private key, and the command groups. Three more join them when needed:

- **Poll when idle**: when no game is running, the console has nothing urgent
  to say. Polling every 30 s at rest and every 10 s in game asks less of it
  without losing sight of anything.
- **Wake on network**: the console's hardware address. Once filled in, it
  brings up the **Turn on** command, which sends a magic packet over the
  network — a console that is off no longer has an IP address, its network
  card answers instead. A Raspberry Pi cannot wake up this way; an x86 machine
  often can, if its BIOS allows it.
- **Games folder**: for a cabinet that keeps its ROMs elsewhere, on an
  external drive or a network share.

## Command groups

A device can create about thirty commands. Groups decide what is shown:

| Group | Contents | Default |
| --- | --- | --- |
| Current game | Game, system, emulator, box art, quit, launch a game | ticked |
| System measurements | Temperature, CPU, memory, disk, version, address | ticked |
| Control | Shut down, reboot, restart the frontend, volume | ticked |
| Cabinet hardware | Board, LEDs, gamepads, machine, patron flavour | ticked |
| Cabinet LEDs | Turn on, turn off, colour, blink | unticked |
| RetroAchievements challenges | Points, ranking, latest challenges | unticked |
| Recalbox challenges | The running challenge, time left, our rank, the podium | unticked |
| Kodi | Launch Kodi | unticked |
| Driven screen | Brightness, turn the screen on and off | unticked |
| SSH command | Runs on the console whatever it is given | unticked |

Unticking a group **hides** its commands without deleting them: their history
and the scenarios using them stay intact, and ticking it back brings them into
view unchanged.

# Commands

## Information

| Command | What it says |
| --- | --- |
| Online | The console answers over SSH |
| State | Menus, Playing, Demo, Sleep, Kodi, Frontend stopped, Offline |
| Game running | Binary, handy in a scenario |
| Game, System, Emulator, Core, Game path | What is running or selected |
| Box art | The game's box, shown on the dashboard |
| Developer, Publisher, Genre, Region, Number of players, Favourite | What the frontend says about the game |
| Game being played | The game actually **played**, frozen on the last session. "Game" follows the selection, which scrolls by itself in the menus |
| Game description | The synopsis, read from the gamelist when the session starts; it shows on hover over the box art |
| Game clip | The path of the preview video on the console; the plugin does not fetch it |
| Latest screenshot | The path of the latest screenshot, in `/recalbox/share/screenshots` |
| Last event | The frontend's last event (`rungame`, `endgame`, `sleep`…) |
| Game length | Measured between start and end, logged: Jeedom turns it into statistics |
| Frontend running | EmulationStation is up |
| Temperature, CPU load, Memory used | The state of the machine |
| Free space, Disk used | On the `/recalbox/share` share |
| Uptime, Recalbox version, Network name, IP address | |
| Volume, Menu music, Music volume | As Recalbox recorded them |
| Music playing | The track playing in the menus, title and artist |
| Board | The cabinet's board, recognised by what it exposes: All-in-One, RGB Dual, JAMMA, JVS |
| Driveable LEDs, Gamepads plugged, Gamepad details, Machine | What the cabinet holds |
| Power supply | What the Raspberry Pi says about its current: a cabinet's most common failure |
| Current challenge, Challenge game | What Recalbox is running right now |
| Time left on the challenge | "6 hours", "3 days", "over" |
| Challenge rank, Challenge score, Challenge GGs | Where we stand, logged |
| Ranked players, Challenge summary, Top of the leaderboard | A hundred players ranked, the first five |
| Gamepad battery, Battery details | Wireless gamepads' levels; the lowest one, and the detail. Empty when there are none |
| Network, Update branch | Gigabit Ethernet, Wi-Fi and its SSID; stable, beta or alpha |
| Systems installed, Games in the library | Counted once an hour |
| Patron | The flavour of the support key, without the key itself |
| Brightness | « Driven screen » group |

## Actions

| Command | What it does |
| --- | --- |
| Refresh | Forces an immediate poll |
| Shut down / Reboot | Stops the running emulator, then powers off or reboots |
| Turn on | Wakes the console over the network, if its hardware address is set |
| Quit the game | Closes the emulator and goes back to the menus |
| Restart the frontend | Restarts EmulationStation |
| Launch Kodi | If Kodi is installed on the console |
| Set the volume | 0–100 slider, applied at once and kept |
| Launch a game | Title = the system, message = the game path |
| SSH command | A shell command of your choice, in the message |
| Turn the screen on / off, Set the brightness | « Driven screen » group |
| Turn the LEDs on / off, Set their brightness | « Cabinet LEDs » group |
| LED colour | A plain colour, as `#FF0000` or `255 0 0`, in the message |
| A console's colours | A system name in the message: the buttons take its colours |
| Blink the LEDs | Three blinks, then the LEDs go back to how they were |

# Launching a game from a scenario

The **Launch a game** command is of type *message*: the **title** carries the
system (`snes`, `megadrive`…), the **message** carries the game path. The
console's **Games** tab lists what it holds and copies a path in one click.

The plugin calls Recalbox's own launcher, the one EmulationStation uses. The
frontend is not told about it: it takes over again when the emulator closes.
If a game is already running, it is stopped first.

# The cabinet LEDs

An **All-in-One** board lights every button with an RGB LED. The plugin
recognises them — 36 on a two-player cabinet — and can drive them: on, off,
brightness, a plain colour, a blink, or the colours a given console would give
its buttons.

The dashboard tile shows every key's real state, laid out like the panel: the
stick, the six buttons in two offset rows, and the service keys above, for each
player. Recalbox paints them with the emulated
console's colours — so the cabinet visibly changes outfit from one system to
the next.

Two things to know. Recalbox takes the LEDs back at every game or system
change: a colour set from Jeedom holds until then. And the board's two service
LEDs — status and test — are left alone; only the players' buttons and the
hotkeys are driven.

A scenario can therefore blink the cabinet when the washing machine is done,
or turn it red when a camera sees someone.

# Challenges

Recalbox plays along with [RetroAchievements](https://retroachievements.org/):
the console keeps the player's name, and the achievements live on the site.

For the plugin to read them, paste your account's **API key** into its
configuration — it sits in the account settings, on the site. It is stored
encrypted, and never leaves your Jeedom except to query RetroAchievements.

The plugin then reports the points, the ranking, the challenges earned today,
the latest one, the current game's progress and what the site says the player
is doing. All of it is read again every quarter of an hour, and on demand with
**Read the challenges again**.

Without a key the group does nothing: the player's name and the account state
are still read from the console.

# Real-time events

Without them, a game that starts only shows up in Jeedom at the next poll.
With them, it is immediate.

EmulationStation publishes each of its events — `rungame`, `endgame`,
`sleep`, `shutdown`… — on an MQTT bus. The plugin has two ways in, and picks
one on its own.

## Jeedom subscribes directly

On recent Recalbox versions that bus accepts connections from the network.
Jeedom then subscribes to it itself: **nothing is placed on the console**,
nothing to restart, nothing to maintain. The daemon log says so:

```
Arcade cabinet: console bus listening
```

The same bus also publishes the machine's temperature and load, every second.
The plugin keeps one reading every fifteen seconds — twice as often as its own
polls, and without opening an SSH session.

## Otherwise, a relay on the console

If the bus only answers locally — [as the Recalbox wiki
documents](https://wiki.recalbox.com/en/advanced-usage/scripts-on-emulationstation-events)
— the plugin places on the console a fifty-line script,
`/recalbox/share/userscripts/jeedom-recalbox(permanent).sh`, which listens to
the bus on site and calls Jeedom on every event. The `(permanent)` in its name
asks the frontend to restart it at every boot.

That script carries a **token specific to this console**, not the plugin's API
key: the `/recalbox/share` folder is shared over Samba without a password, and
what sits there can be read from the whole network. The token allows one thing
only — announcing this console's events.

The plugin removes that script by itself as soon as it can do without it. The
**Reinstall** button rewrites it and restarts it right away. Untick
**Real-time events** if you would rather Jeedom stuck to its polls: the script
is then removed as well.

# Security

- The SSH password is **encrypted** in Jeedom's database.
- Each console's **SSH fingerprint** is remembered at the first connection. If
  it changes, the plugin stops and says so: either the console was reinstalled
  — the **Forget the fingerprint** button starts over — or someone is
  answering in its place.
- The **SSH command** runs on the console whatever it is given. It is only
  created if you tick its group.

# The Health page

`Analysis → Health` gives the plugin's state on one page: dependencies,
daemon, Jeedom address as the consoles see it, then one line per console —
online or not, Recalbox version, detected board, time of the last poll — and
one line for its event relay. Every shortcoming comes with what to do about
it.

# Scenario examples

**Switch off a forgotten cabinet.** Trigger: time, midnight. Condition:
`Game running == 0`. Action: `Shut down`. The cabinet no longer spends the
night sitting in the menus.

**Dim the room when a game starts.** Trigger: `Game running` turns to 1.
Actions: lower the lights, switch on the LED strip behind the screen. Going
back to the menus does the opposite.

**Warn on the cabinet.** Action: `Blink the LEDs`, from any scenario — the
washing machine finishing, someone at the door. The keys then go back to
their colours.

**Watch the heat.** Trigger: `Temperature > 80`. Action: a notification. The
tile's curve already shows the trend; the scenario warns you when you are not
looking.

**Launch the evening's game.** Action: `Launch a game`, title `snes`, message
the ROM path — the Games tab copies it in one click.

# What is verified, and what is not

The plugin is developed against a real arcade cabinet: Recalbox 11 on a
Raspberry Pi 5, two-player All-in-One board, 164 systems, 83,706 games. The
split is clear: **the readings have been seen working on that cabinet, the
actions mostly have not.** The former can be watched without disturbing
anything; the latter cut a game short, shut a cabinet down or change a
panel's colours, and have not been run on a machine in use.

## Seen working on the cabinet

Console discovery, polling and reconnection, game and box art, genre,
publisher, description, the game being played, temperature and load, the
Pi's power supply, network, plugged gamepads, library count, real button
colours, menu music, Recalbox challenges, RetroAchievements, events taken
straight from the bus, removal of the relay once it became useless, the
dashboard tile, the Health page, and updating the plugin from GitHub.

## Not yet tried on a cabinet

Every action that acts: launching a game or a random one, quitting the game,
restarting the frontend, shutting down, rebooting, waking on LAN, setting
the volume, driving the LEDs. Some are tested end to end against a fake
console in Docker — game launching, volume, SSH command, event relay —
which checks the code but not how a real cabinet behaves.

Three more need hardware the test cabinet does not have: **gamepad battery
level** (entirely wired), **Kodi** (disabled) and **screen control** (no
backlight).

The full list, and a ten-minute test session to clear these points, are in
[the testing document](../essais.md).

## Not done yet

Netplay (the configuration keys say the feature is enabled, not that a game
is running — it would take cross-checking RetroArch's process with its
connections), the list of paired Bluetooth gamepads, the latest screenshot
shown as an image, the video clip in the tile, and writing settings into
`recalbox.conf`. The details and the reasons are in
[the evolutions notebook](../evolutions.md).

# Frequently asked questions

## The console stays offline

Check that SSH is enabled in EmulationStation, then use *Test the connection*.
The `recalbox_daemon` log details every attempt.

## Games do not show up in real time

The connection test says whether `mosquitto_sub` and `curl` or `wget` are
present on the console. Without them, the relay cannot work.

## An action does nothing

Recalbox's system tools change from one version to the next. The *SSH command*
lets you run the exact equivalent on your version.

## The console changes address on its own

With DHCP, an expiring lease is enough. The plugin recognises it by its name,
corrects the device and tells you. Declaring the console by its name
(`recalbox`) rather than its address avoids the question altogether.
