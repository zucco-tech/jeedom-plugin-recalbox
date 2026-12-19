# Recalbox plugin

Control and watch your [Recalbox](https://www.recalbox.com/) consoles from
Jeedom, without going through the Internet: everything happens over SSH on the
local network.

![Recalbox tile during a game](../images/tuile.png)
![Recalbox tile while browsing the menus](../images/tuile-menus.png)

*An arcade cabinet's tile on the dashboard: the selected game and its box
art, volume, menu music, the running Recalbox challenge and its podium,
achievements, the detected board, the buttons in their real colours, and the
measurements at the foot. Everything is read from a real cabinet, except the
podium's usernames and the RetroAchievements account, which are made up.*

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

- **Jeedom 4.4** or newer, on PHP 8.2 or newer.
- **SSH enabled on the console**: `NETWORK SETTINGS` menu in EmulationStation.
- The password of the console's `root` account: `recalboxroot` by default,
  or the one shown in that same menu if you changed it.
- **Recommended**: the console's event bus (port 1883) answering from Jeedom.
  Recent Recalbox versions do; otherwise the plugin places a small relay on
  the console, and removes it as soon as it can do without.

Nothing else is needed: no Samba share — the plugin reads box art itself,
over SSH —, no web API on the console, no Internet access, except for
RetroAchievements.

Dependencies (Python 3 and paramiko 3.4 or newer) are installed by Jeedom,
in an environment of the plugin's own, from its page.

## Compatibility

| | |
| --- | --- |
| Tested | Recalbox **11.0**, on a **Raspberry Pi 5**, All-in-One board |
| Should work, not verified | Recalbox 9.x and 10.x, other machines |
| Not verified, with fallbacks | Recalbox 8.x |

Not everything depends on the version: the LEDs need an All-in-One board,
challenges a version that supports them, power supply is a Raspberry Pi
reading, and wake on LAN a machine that allows it — which **a Raspberry Pi
does not**.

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
- **Wake on network**: the console's hardware address. Once set, it brings
  up the **Turn on** command, which sends a magic packet over the network — a
  console that is off has no IP address left, its network card answers. It
  can be read on the console itself, over SSH:
  `cat /sys/class/net/eth0/address`.

  **A Raspberry Pi cannot be woken this way**: once off, it cuts its network
  card. On a Pi, leave this field empty — the command would do nothing
  there. An x86 machine often can, if its BIOS allows it.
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

Every command of the plugin, by group. The last column says what is known
about each: **seen working on a real cabinet**, only against a fake
console, not tried yet, or needing hardware the test cabinet lacks. The
details are in [the testing document](../essais.md).

Unticking a group **hides** its commands without deleting them: their
history and the scenarios that use them stay intact.

<!-- commandes:debut -->

### Always present

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Online | info, binary | The console answers over SSH | yes |
| State | info, text | Menus, Playing, Demo, Sleeping, Kodi, Frontend stopped, Offline | yes |
| Refresh | action, button | Forces an immediate poll | not yet |

### Current game

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Current game | info, binary | Binary: a game is running. The stable value for a scenario | yes |
| Game | info, text | The selected game — it follows the clips the frontend scrolls through | yes |
| System | info, text | The system name | yes |
| System id | info, text | Its id: `snes`, `fbneo`… | yes |
| System logo | info, text | The system logo, shown on the tile when no game is selected | yes |
| Emulator | info, text | The emulator | yes |
| Core | info, text | The libretro core | yes |
| Game path | info, text | The game's path on the console | yes |
| Box art | info, text | The game's box art, shown on the tile | yes |
| Game developer | info, text | Who developed the game | yes |
| Game publisher | info, text | Who published it | yes |
| Game genre | info, text | Its genre, without repeats | yes |
| Game region | info, text | Its regions | yes |
| Number of players | info, number | How many players | yes |
| Favourite game | info, binary | Binary: the game is a favourite | yes |
| Game being played | info, text | The game actually **played**, frozen on the last session | yes |
| Session description | info, text | The synopsis of the last session's game, frozen with it | on a fake console |
| Game description | info, text | The displayed game's synopsis, read from its gamelist | yes |
| Game year | info, number | Its release year | yes |
| Game rating | info, number | Its rating, out of five | yes |
| Game clip | info, text | The preview clip's path — the plugin does not fetch it | yes |
| Latest screenshot | info, text | The latest screenshot's path | yes |
| Last event | info, text | The frontend's last event: `rungame`, `endgame`… | yes |
| Game length | info, number | The last session's length, in minutes, logged | on a fake console |
| Finished session | info, text | One line per finished session, logged: game, system, start, end, minutes — enough for a leaderboard | on a fake console |
| Frontend running | info, binary | Binary: EmulationStation is running | yes |
| Quit the game | action, button | Closes the running game | not yet |
| Launch a game | action, message | Title = the system, message = the game's path | on a fake console |
| Launch a random game | action, message | Empty message: the whole library; message = a system: within it | on a fake console |

### System measurements

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Temperature | info, number | CPU temperature | yes |
| CPU load | info, number | CPU load | yes |
| Memory used | info, number | Memory used | yes |
| Free space | info, number | Free space on the share | yes |
| Disk used | info, number | Share of the disk in use | yes |
| Uptime | info, number | How long the console has been up | yes |
| Recalbox version | info, text | The Recalbox version | yes |
| Network name | info, text | The console's network name | yes |
| IP address | info, text | The console's address | yes |

### Control

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Volume | info, number | The main volume | yes |
| Menu music | info, binary | Binary: menu music is on | yes |
| Music volume | info, number | The menu music volume | yes |
| Music playing | info, text | The track playing in the menus, title and artist | yes |
| Shut down | action, button | Shuts the console down cleanly | not yet |
| Reboot | action, button | Reboots the console | not yet |
| Turn on | action, button | Wake on LAN. Only exists when the MAC address is set | hardware missing |
| Restart the frontend | action, button | Restarts EmulationStation | not yet |
| Set the volume | action, slider | Sets the main volume | on a fake console |

### Cabinet hardware

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Board | info, text | The detected board: All-in-One, RGB Dual, JAMMA, JVS | yes |
| Driveable LEDs | info, number | How many LEDs the plugin can drive | yes |
| Gamepads plugged | info, number | How many gamepads are plugged in | yes |
| Gamepad details | info, text | Their names | yes |
| Gamepad battery | info, number | The lowest wireless gamepad level; empty when there are none | hardware missing |
| Battery details | info, text | Each wireless gamepad and its level | hardware missing |
| Power supply | info, text | What the Pi says about its power | yes |
| Network | info, text | Gigabit Ethernet, Wi-Fi and its SSID… | yes |
| Update branch | info, text | Recalbox's update branch | yes |
| Systems installed | info, number | Systems installed, counted hourly | yes |
| Games in the library | info, number | Games in the library, counted hourly | yes |
| Machine | info, text | The machine | yes |
| Patron | info, text | The Patreon tier, without the key | yes |

### Cabinet LEDs

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| LED brightness | info, number | Button brightness | yes |
| Key colours | info, text | The real colour of each key, for the tile | yes |
| Turn the LEDs on | action, button | Turns the buttons on | not yet |
| Turn the LEDs off | action, button | Turns the buttons off | not yet |
| Set the LED brightness | action, slider | Sets their brightness | not yet |
| LED colour | action, message | A single colour: `#RRGGBB` or `255 0 0` | not yet |
| A console’s colours | action, message | Gives the panel back its system colours — run it after a test | not yet |
| Blink the LEDs | action, button | Makes the buttons blink | not yet |

### RetroAchievements challenges

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| RetroAchievements player | info, text | The console's RetroAchievements account | yes |
| Challenges enabled | info, binary | Binary: achievements are enabled | yes |
| Hardcore mode | info, binary | Binary: hardcore mode | yes |
| Challenge points | info, number | The account's points | yes |
| Ranking | info, number | Its ranking | yes |
| Today's challenges | info, number | Achievements unlocked today | yes |
| Last challenge | info, text | The latest achievement | yes |
| Game's challenges | info, number | Progress on the current game | yes |
| Currently | info, text | What RetroAchievements says about the session | yes |
| Read the challenges again | action, button | Reads the account from RetroAchievements again | yes |

### Recalbox challenges

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Current challenge | info, text | The running Recalbox challenge | yes |
| Challenge game | info, text | Its game | yes |
| Time left on the challenge | info, text | The time left | yes |
| Challenge rank | info, number | Your rank, logged | yes |
| Challenge score | info, number | Your score, logged | yes |
| Challenge GGs | info, number | Your GGs | yes |
| Ranked players | info, number | How many players are ranked | yes |
| Challenge summary | info, text | "Not played yet", or your place | yes |
| Top of the leaderboard | info, text | The top five, for the podium on the tile | yes |

### Kodi

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Launch Kodi | action, button | Launches Kodi | hardware missing |

### Driven screen

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| Brightness | info, number | Screen brightness, if driven | hardware missing |
| Turn the screen on | action, button | Turns the screen on | hardware missing |
| Turn the screen off | action, button | Turns the screen off | hardware missing |
| Set the brightness | action, slider | Sets the screen brightness | hardware missing |

### SSH command

| Command | Type | What it says, or does | Tested on a cabinet |
| --- | --- | --- | --- |
| SSH command | action, message | Runs the message text on the console | on a fake console |

<!-- commandes:fin -->

# Launching a game from a scenario

The **Launch a game** command is of type *message*: the **title** carries the
system (`snes`, `megadrive`…), the **message** carries the game path. The
console's **Games** tab lists what it holds and copies a path in one click.

The plugin calls Recalbox's own launcher, the one EmulationStation uses. The
frontend is not told about it: it takes over again when the emulator closes.
If a game is already running, it is stopped first.

# Recalbox challenges

Recalbox runs challenges: a game, rules, an end date, and a worldwide
leaderboard. The cabinet keeps three files in
`/recalbox/share/system/challenges`:

| File | What it holds |
| --- | --- |
| `current.json` | the running challenge: name, game, system, end, and the top hundred |
| `standing.json` | our place: `rank`, `ggs` |
| `moves.json` | everyone's moves on the leaderboard |

The plugin reads them **every five minutes** — a challenge does not move
faster. `current.json` weighs some forty kilobytes, almost entirely the
rules' code: only what is shown gets fetched.

The tile shows the running challenge, the time left and the top three; the
summary says where you stand, or "Not played yet".

Not to be confused with **RetroAchievements**, which is another group: those
are read from the RetroAchievements site with an API key, and follow an
account, not a cabinet.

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

# RetroAchievements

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

# The tile's images

The tile shows a picture of what is on screen: the box art of the highlighted
game, or the system logo when no game is highlighted. Both live on the
console — the plugin fetches nothing from the internet.

## The game's box art

Every announcement from the frontend carries the path to the game's box,
`BoxPath`, falling back to its screenshot. Jeedom only receives the path, not
the file: when the browser draws the tile, it asks
`core/php/recalbox.image.php` for the image, which has the daemon read it
over SFTP and drops it in Jeedom's temporary folder. Twelve images per
console are kept, the oldest are dropped. Expect about a hundred
milliseconds for a box that has to be fetched, and nothing at all for one
already there.

Clicking the box opens the game's full sheet.

## The system logo

In the system carousel, and inside virtual systems — Favorites, All games,
Last played, the arcade manufacturers — no game is selected, so there is no
box to show. The tile then displays the system logo, where the box usually
goes.

The plugin looks for it where the frontend looks itself, in this order:

1. **The theme in use**, under `data/arts/systems_assets`: the system logo,
   then the console artwork, picked by region and language just as
   EmulationStation does — `snes-eu-console.svg`, `favorites-logo-fr.svg`.
   That is what you recognise a physical system by.
2. **The logos Recalbox keeps apart**, in
   `/recalbox/system/resources/logos`: three hundred and sixteen systems,
   where a theme only draws some of them. Of the forty or so arcade
   manufacturers, `recalbox-next` covers six; the rest come from here.
3. **The carousel icon**, for want of anything better.

The logo is only looked up when the system changes, then remembered: moving
through the carousel costs one lookup per system, and nothing at all the
second time round.

## Why browsing announces two things

While moving through its lists, the frontend emits not one event but two,
alternating: `gamelistbrowsing`, which says everything about the highlighted
game, and `systembrowsing`, which says nothing about it. The plugin does not
let the second wipe what the first has just learned — otherwise the box art
would vanish the moment it appeared. It only serves to follow the system
being browsed.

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
publisher, description, the game being played, the system logo in the menus,
the virtual systems and the arcade sub-menus, temperature and load, the
Pi's power supply, network, plugged gamepads, library count, real button
colours, menu music, Recalbox challenges, RetroAchievements, events taken
straight from the bus, removal of the relay once it became useless, the
dashboard tile, the Health page, and updating the plugin from GitHub.

## The actions, tried one by one

They were, on 24 September 2026, on the development cabinet: Recalbox 11 on
a Raspberry Pi 5.

| Action | Result |
| --- | --- |
| Refresh, Reload challenges | works |
| Set the volume | works, and the value read back follows |
| LEDs: on, off, brightness, colour, a console's colours, blink | all work |
| SSH command | works |
| Launch Kodi, then Quit game | both work, there and back |
| Screen on / off, Set brightness | refuse, this cabinet has no controllable screen |
| **Launch a game, Launch a random game** | **fail on Recalbox 11** — see below |

On Recalbox 11 the frontend keeps the screen: an emulator started behind its
back never gets it and exits at once. Nor can the frontend be asked to do it
— its MQTT topics only publish events, and its API has no launch route. The
command therefore fails outright, reporting what the launcher said. It
remains useful on older Recalbox versions, where launching directly worked.

Three actions are not run lightly on a cabinet in service — **Shut down**,
**Reboot** and **Wake on LAN**, the last one beyond a Raspberry Pi — and
**gamepad battery level** cannot be shown by an entirely wired cabinet.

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
