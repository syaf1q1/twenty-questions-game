# Twenty Questions

A game of deduction against an AI host. The host thinks of a secret (an animal, a food, an object or a place) and you
find it by asking yes/no questions. Ask well, guess before your moves run out, and climb the leaderboard. There is also a
**Mind Maze** mode: a 3D maze where you collect keys, dodge phantoms and ask the host at question crystals before you open
the vault with your guess.

## Download (version 1.0.0)

| Your computer | Download | Size |
|---|---|---|
| Windows 10 or 11 (64-bit) | **[TwentyQuestions-Setup-1.0.0.exe](https://github.com/syaf1q1/twenty-questions-game/releases/download/v1.0.0/TwentyQuestions-Setup-1.0.0.exe)** | about 30 MB |
| Linux, 64-bit (Ubuntu 22.04 or newer, Debian 12 or newer) | **[TwentyQuestions-1.0.0-x86_64.AppImage](https://github.com/syaf1q1/twenty-questions-game/releases/download/v1.0.0/TwentyQuestions-1.0.0-x86_64.AppImage)** | about 52 MB |

Both files are also on the [v1.0.0 release page](https://github.com/syaf1q1/twenty-questions-game/releases/tag/v1.0.0). Newer versions, when there are any, appear on the
[Releases page](https://github.com/syaf1q1/twenty-questions-game/releases/latest).

## Play it (no programming needed)

1. **Download** the installer for your computer from the [Download](#download-version-100) table above:
   `TwentyQuestions-Setup-1.0.0.exe` for Windows or `TwentyQuestions-1.0.0-x86_64.AppImage` for Linux.
2. **Run it.**
   - Windows: double-click `TwentyQuestions-Setup-1.0.0.exe`, then Next, Next, Finish. Windows may say **"Windows protected your PC"** because the
     game is not code-signed: click **More info**, then **Run anyway**.
   - Linux: right-click the file, Properties, Permissions, tick **Allow executing file as program** (or run
     `chmod +x TwentyQuestions-1.0.0-x86_64.AppImage`), then double-click it.
3. **Open the game** from the Start menu or the desktop icon (Windows), or by double-clicking the AppImage (Linux).
   Your browser opens the game, and a small "Twenty Questions is running" window appears. Closing that window stops the game.
4. **First time only:** a setup window asks for your **OpenAI API key**. Get one at
   [platform.openai.com/api-keys](https://platform.openai.com/api-keys), paste it, press **Test key**, then
   **Save and play**. Adding an email address and its *app password* is optional: it is only needed if you want
   **Forgot password** to work. Without it, press **Skip email**.

   ![The first-run setup window](docs/setup-popup.png)
5. **Create an account and play.** Pick Easy, Medium or Hard on the start cover and press Start.

### The rules

- The host thinks of a secret and tells you its category.
- Each **question**, **guess** and **hint** uses one move. On Medium you have 20 moves.
- The host answers only **yes**, **no**, **sometimes** or **unsure**.
- A hint unlocks after 10 moves on Medium (after 3 on Easy, none on Hard).
- Guess the secret before your moves run out to win. Fewer moves means more points: 100 points minus 5 for every extra move
  (at least 10), times the level bonus.
- The clock only runs while you play; Pause (or leaving the tab) stops it.

### Controls

| Game | Keys |
|---|---|
| Classic | Type a question and press **Enter**. **Space** starts or resumes, **Esc** pauses |
| Mind Maze | **Arrow keys** or **W A S D** to walk, **Space** or **F** to punch a phantom, **P** to pause, **V** to switch view, **M** for the big map. The full-screen button is on the game screen. On touch screens use the joystick |

### Your OpenAI key and what it costs

The AI host runs on **your own** OpenAI key, so OpenAI charges **your** account. A full 20-move game costs about
**$0.00067** (less than a tenth of a US cent), so 1,000 games cost about $0.67
(measured over 20 games with gpt-6-luna, see [submission/cost_report.md](submission/cost_report.md)).
The key stays on your computer and is never shown again in full.

### Where your data lives

Your accounts, games, leaderboard and settings (including your key) are kept in your own data folder, not in the install folder:

- Windows: `%APPDATA%\TwentyQuestions` (open it by typing that into the File Explorer address bar)
- Linux: `~/.config/twenty-questions`

Updating the game keeps this folder.

### Uninstall

- Windows: Settings, Apps, **Twenty Questions**, Uninstall (or Start menu, Uninstall Twenty Questions). It asks
  **"Also remove my data?"**. Choose Yes only if you want to delete your accounts and saved key too.
- Linux: delete the AppImage file. To delete your data as well, delete `~/.config/twenty-questions`.

### Troubleshooting

| Problem | What to do |
|---|---|
| The page does not open | Look for the "Twenty Questions is running" window and press **Open the game**, or open `http://localhost:8401` in your browser yourself |
| "OpenAI rejected your API key" or "no credit left" | The setup window opens again by itself. Paste a working key, or add credit at platform.openai.com/settings/organization/billing |
| Port in use | The game picks the next free port by itself (8402, 8403 ...). Use the address shown in the "running" window |
| I want to change my key or email | Click the **gear** button (Settings) at the top of the page |
| Forgot password says it is off | You skipped email. Add an email and app password in Settings |
| Something else | On Windows the game writes its messages to `game.log` in your data folder. On Linux, start the AppImage from a terminal to see them |

## Developers

Running from source, tests, building the installers and how to contribute: see [DEVELOPING.md](DEVELOPING.md).
How the page talks to the backend: see [ARCHITECTURE.md](ARCHITECTURE.md).

## Difficulty levels
Pick **Easy**, **Medium** or **Hard** on the Start cover of either game (the choice is remembered).
Changing the level before pressing Start swaps the waiting game for a new one, and it does not count as a loss.

| | Easy (beginners) | Medium (original) | Hard |
|---|---|---|---|
| Classic moves | 30 | 20 | 15 |
| Classic hints | 3, after 3 moves | 1, after 10 moves | none |
| Maze size | 11 × 11 | 15 × 15 | 19 × 19 |
| Maze time / moves | 5 min / 30 | 3 min / 20 | 4 min / 15 |
| Keys / hearts / phantoms | 1 / 5 / 1 (slow) | 3 / 3 / 3 | 4 / 2 / 5 (fast) |
| Maze extras | wider sight, exit on the map, torch after 3 moves | | |
| Beginner help | first letter, length and the list of possible answers (click one to guess) | | |
| Points | × 0.5 | × 1 | × 1.5 |

Settings live in `rules.LEVELS` (classic) and `maze.LEVELS` (maze).

## Mind Maze

Find the secret in a 15 x 15 maze, a new one every game, against a 3-minute clock.
The maze is real-time 3D with Three.js (`components/MazeScene.vue`). Every model and texture is built in code
(no model or image files), and there are two views of the same game:

| View | Look | Controls |
|---|---|---|
| **Adventure** | Low mossy ruins in a sunny meadow with trees, rocks, bushes and flowers; camera above and behind | Arrows / WASD move up, down, left, right on the map |
| **Hedge maze** | Tall green hedges, grass, sky and trees; camera right behind the hero's back | W / ↑ forward, S / ↓ back, A D / ← → turn 90° |

- Switch views with the HUD button, the side panel or **V**. All game state lives in `pages/maze.vue`,
  so switching only rebuilds the scenery: position, time, score, keys, hearts and items are kept.
- **Radar** (`components/MiniMap.vue` with `radar`): a round map centred on you with a view cone, drawn from the
  server's real maze grid with fog of war. It shows only the ⭐ exit (pinned to the rim when off the radar) and
  phantoms, which it senses through the fog. Click it or press **M** for the large map, which shows every item.
- **Phantom warning**: when a phantom is 4 steps or fewer away (walking distance), the radar rim pulses red, an
  alert under it says how far and which way (north/east… or ahead/behind/left/right in the hedge view), and a ping sounds.
- **Full screen** button (Esc exits). Phones without element full screen get a window-sized stage instead.
- On-screen **joystick** (touch or mouse), plus **Punch** and **Torch** buttons. Swipes still work.
- HUD: hearts, live score, timer, keys, mini-map, view switch, full screen and pause.
- Walls are solid: the browser checks every step and the server replays it again.

- **Start / Pause** (or Space / P): the clock only runs between them. Leaving the tab pauses the game.
- **?** question crystals: ask the AI host one yes/no question (1 move). Phantoms can't touch you there or at the vault.
- Clue scrolls: a free fact about the secret, picked up just by walking over them.
- **3 keys**: walk over them to pick them up. The exit (vault) stays sealed until you have all of them.
- The exit: marked by a light beam (and a gate in the hedge view); the only place to guess (1 move). A wrong guess sends you back to the start.
- The start is marked by a flag.
- 3 phantoms wander (and sometimes chase). A hit costs 1 of your **3 hearts** and sends you back to the start; no hearts left loses the case.
- **Punch** (Space, F or the round button): stuns phantoms within 2 cells for 3 seconds. 6-second cooldown.
- After 10 moves the torch lights the whole maze for 5 seconds (1 move).
- Score = 100 − 5 per extra move (min 10) + 1 point per 6 seconds left (max 30).

The server keeps the maze, items, position, moves, keys, hearts and clock in its database and replays every step,
so walls can't be walked through and the vault can't be opened without the keys. Phantoms are animated in the browser.

