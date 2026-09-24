# Changelog

## 1.3.19

- Box art that is announced but missing from the console no longer leaves an
  empty frame: the system logo is served instead. A gamelist sometimes names a
  file that is no longer there, and we returned a one-pixel image that no
  display can tell apart from real box art. The fallback happens at the
  source, so tiles, widgets and screens asking for the image need no change.

## 1.3.18

- Regenerating Jeedom's API key no longer leaves the plugin silent with no
  explanation. A running daemon keeps the old key, and its posts were rejected
  silently: the plugin looked dead. Jeedom now shows a message — "restart the
  daemon from the plugin page" — and the daemon logs an error, visible even at
  the default log level. The message clears as soon as values come back.

## 1.3.17

- A failed connection explains why, in French or English depending on Jeedom,
  instead of echoing the SSH library's error. "Authentication failed." becomes
  "The console refused the password. The root account's password is shown
  under NETWORK SETTINGS, on the console." Same for an unknown name, a console
  that does not answer, and a changed SSH fingerprint.

## 1.3.16

- The daemon moves to a free port by itself when its own is already taken. It
  used to refuse to start and name the culprit, which was honest but left the
  installation up to the user: a freshly installed plugin should work without
  anyone picking a number for it. The new port is remembered, and the log says
  which one.

## 1.3.15

- A game launch that fails says so. On Recalbox 11 the frontend keeps the
  screen: an emulator started behind its back exits at once, yet the command
  still reported success. It now reports what the launcher said. The
  documentation covers the case, and the actions are listed one by one with
  the result of trying them on a real cabinet.

## 1.3.14

- **Launching a game** works again on Recalbox 11. Its launcher now requires
  the emulator and its core on top of the system and the game: without them
  it prints its usage and nothing starts. The plugin takes the user's choice
  from `recalbox.conf`, or asks the frontend for its list of systems. Older
  Recalbox versions, which did without, still launch without them.
- The command reported "launch requested" without checking anything. It now
  gives the launcher time to refuse, and reports the refusal.

## 1.3.13

- **Quit game** now also closes Kodi. Recalbox's launcher only targets
  emulators: a cabinet sent to Kodi could only come back with a gamepad in
  hand, even though the plugin offers the button that sends it there.
- **Screen on / off** reported success on a cabinet with neither a
  controllable backlight nor `vcgencmd display_power` — the case of a
  Raspberry Pi 5. They now refuse and say so, as the brightness setting
  already did.

## 1.3.12

- **LED colour**: asking for green lit up red. The All-in-One board's WS2812B
  are wired green, red, blue, while their driver announces the opposite
  order. The plugin corrected that misleading announcement when reading — it
  is what gives the tile its true colours — but not when writing. Found by
  trying the action on a real cabinet.

## 1.3.11

- The **Box art** widget now follows the shape Jeedom gives its own: it set a
  `style` attribute from a placeholder the core never fills, and it lacked the
  equipment id the other widgets carry. It no longer needs the home-made
  placeholder the plugin substituted afterwards, nor the code that did it.

## 1.3.10

A review of possible conflicts with other plugins.

- The daemon refuses to start on a port that is already taken, and says so.
  Until now it started without being able to listen, and Jeedom only reported
  "unable to start" thirty seconds later.
- Four of the tile's style rules applied to the whole dashboard, and so to
  other plugins' widgets. They are now confined to the tile.
- The **Box art** widget also styled the tile's image, which carries the same
  class, and it subscribed to updates in a way that could unsubscribe the
  tile from the same command. Its own class now, and the subscription goes
  through the function Jeedom provides for it.
- The connection test's MQTT client introduced itself as "jeedom". A broker
  kicks the connected client when another shows up under the same name: the
  test could cut another plugin's connection, or that of a console tested at
  the same time. Each attempt now carries a name of its own.

## 1.3.9

- Dependencies are handed back to the Jeedom core. The plugin kept a second
  opinion, which spawned a Python interpreter on every daemon status check —
  five times a minute at times — and watched a progress file the core never
  writes: during an installation it reported "missing" instead of "in
  progress", and the core started another install on top of the running one.
  The check that actually mattered, "does paramiko import", now goes through
  the hook meant for it. The Health page and the crons each save two hundred
  milliseconds.
- An orphaned daemon whose PID file has vanished is now recognised: without
  that it survived the plugin being deactivated, holding the command port.

## 1.3.8

- An equipment's **Commands** tab is readable again: with no width declared,
  the name column was squeezed by the type dropdowns, to the point of
  breaking "jeu_en_cours" one letter per line.

## 1.3.7

- A console that does not answer while its logo is looked up no longer stays
  without an image until the daemon restarts: the failure is no longer kept as
  an answer, and the next poll asks again.
- With no game selected, the tile no longer leaves an empty line above the
  system name.

## 1.3.6

- Physical systems get their console artwork back. The previous version read
  Recalbox's logo folder before the theme, replacing the drawn SNES with its
  bare logo. The theme comes first again; Recalbox's logos now only fill what
  it does not draw — the arcade manufacturers, and the systems that had
  nothing but a carousel icon.

## 1.3.5

- Arcade sub-menus now have their logo. The theme only covers six of the forty
  or so manufacturers Recalbox offers, leaving Atari, Namco or Taito with no
  image. The plugin now reads Recalbox's own logo folder — the one the
  frontend itself looks at first, three hundred and sixteen systems — and only
  falls back to the theme.

## 1.3.4

- The tile now shows the system logo when no game is selected: while moving
  through the system carousel, and inside virtual systems — Favorites, All
  games, Last played — the box art slot stayed empty. The logo comes from the
  console's own theme, picked by region and language just as the frontend
  does.

## 1.3.3

- The box art no longer vanishes while browsing the console's menus. As you
  move through its lists, the frontend announces the highlighted game and the
  system carousel in turn; the latter says nothing about a game, and the
  plugin took it at its word — it wiped the box the former had just shown.
  The tile now keeps the game on screen and simply follows the system being
  browsed.

## 1.3.2

- Discovery asks the network who is there, instead of trying two hundred and
  fifty-four addresses: one multicast question, three seconds, and the
  consoles answer by themselves. Scanning remains as a fallback when nothing
  announces itself.
- A console with SSH disabled now shows up in the list, with what to do to
  enable it. It used to be recognised, then dropped without a word.
- A console's name can also come from the network's DNS, when it does not
  broadcast one itself.

## 1.3.1

- Discovery recognises a console by its API or its event bus, no longer only
  by its web manager: a cabinet whose name doesn't say "recalbox" and whose
  manager is disabled stayed invisible. The bus must speak Recalbox to
  count — a home-automation MQTT broker is not a console.
- The Health page no longer worries about a cabinet that is off: it says
  since when it has been offline. Only a console never reached is still
  flagged, with what to check.

## 1.3.0

- The displayed game's sheet: its description, year and rating, read in one
  pass from the gamelist and kept in memory — the scrolling clips don't
  re-read a game already seen. On the tile, the description fits on two
  lines; a click on the box art opens the full sheet.
- Every finished session leaves a logged line: game, system, start, end,
  length. Enough for a leaderboard without keeping anything elsewhere.
- Demos no longer count as sessions.
- Four command names lost their apostrophe, which Jeedom strips from names:
  they are restored, without touching any you renamed yourself.

## 1.2.2

- The daemon's command port moves from 55830 to 55840: the former was
  already the Anycubic plugin's, and both daemons could not run together.
  An install that set its port by hand keeps it.

## 1.2.1

- Fix: a fresh install received paramiko 2.9.0, which no longer imports
  with a recent cryptography, and the daemon refused to start. The minimum
  moves to 3.4, and an install that received 2.9.0 is detected and repaired
  by reinstalling the dependencies.

## 1.2

- Jeedom subscribes straight to the console's event bus when it allows it:
  nothing is placed there any more, and a relay already in place is removed.
  Temperature and load follow the bus, every fifteen seconds.
- The music currently playing, named from Recalbox's playlist or from the
  file's own tags.
- The game in detail: developer, publisher, genre, region, number of players,
  favourite — and the box art rather than the screenshot.
- The Raspberry Pi's power supply, flagged on the tile when it weakens.
- The game actually being played, distinct from the one hovered in the
  menus, and the game description read from its gamelist.
- Recalbox challenges: the running one, time left, our rank and the podium,
  read from share/system/challenges. They replace the "challenge of the
  month", which read a stale configuration key.
- Labels built by the daemon now follow Jeedom's language.
- The "Playing" state label changed.
- The tile wakes the cabinet: an "On" button when it is offline and a MAC
  address is set.
- Launch a random game, across the library or within one system.
- Wireless gamepads' battery levels.
- Each game's length, measured between start and end, and logged.
- The game's preview clip and the latest screenshot.
- Gamepad names, network type, update branch, the Recalbox challenge of the
  month, the number of systems and games.

## 1.1

- Wake the console over the network, adaptive polling at rest, configurable games folder.
- Health page: daemon, callback address, state of every console and its relay.
- Dashboard tile: box art, temperature and load curves, arcade panel with the
  keys' real colours, measurements in the footer.
- Cabinet hardware: board, LEDs, gamepads, machine, patron flavour.
- Driving an All-in-One board's LEDs.
- RetroAchievements challenges.
- Console detection by scan and NetBIOS name, five times faster.
- Fixes brought by a real cabinet: colour reading (the board announces RGB and
  wires GRB), button order, relative gamelist paths, tile refresh.

## 1.0

First release.

- Console detection on the network, over mDNS, with a range scan as a fallback.
- Periodic SSH poll: frontend state, current game and system, emulator, box art, temperature, load, memory, free space, volume, version.
- Frontend events in real time, through a relay placed on the console.
- Actions: shutdown, reboot, quit the game, restart the frontend, Kodi, volume, screen, launch a game, SSH command.
- Commands split into groups, ticked per console.
- Dashboard tile: current game, box art, volume, measurements and buttons.
- Cabinet hardware: board, LEDs, gamepads, machine, patron flavour.
- Driving an All-in-One board's LEDs: on, brightness, colour, blink, a console's colours.
- RetroAchievements challenges: points, ranking, today's challenges, last one, game progress.
- Key colours on the tile: one dot per button, player by player.
- Address follow-up: a console that changes address is found again by its name.
