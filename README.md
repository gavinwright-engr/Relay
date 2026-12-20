# <img src="web/mark.svg" width="33" alt=""> Relay

Record games on a DGT e-Board, recover games from its memory, and review them with Stockfish on your Mac. The board can stay unplugged while you review.

[Get started](#get-started) · [Record](#record-a-session) · [Recover](#recover-stored-games) · [Review](#review-a-game) · [Back up](#keep-your-games)

![Relay reviewing the Opera Game after White castles long, with a synchronized move list and Stockfish graph](docs/images/review.png)

**Early release · One board · macOS**  
The recorder has been exercised with saved DGT data and a simulated serial connection. USB and paired Bluetooth still need end-to-end testing on physical hardware. Try a short game before relying on Relay for a full session.

## Get started

1. Download the repository with **Code → Download ZIP** and extract it. Keep the folder together.
2. Open **Start Relay.command** on a Mac with Python 3.9 or newer. Keep Terminal open while you use Relay. Your default browser opens a local page.
3. Select **New recording** to connect a board, **Import** to open a PGN, or **All games → New game** to enter moves by hand.

Relay is distributed as source. There is no signed installer. To start from Terminal in the extracted directory, run

```sh
python3 -I -B relay.py
```

The Python libraries, fonts, chess pieces and single-threaded Stockfish engine are bundled. There is no package install or account setup. Use a recent browser with WebAssembly support. To quit, choose **Settings → Quit Relay** or press Control-C in Terminal. Closing a tab leaves recording running.

## Record a session

Close LiveChess and other programs using the board. Connect a USB data cable or pair a Bluetooth Classic board in macOS. Select the board's serial port. A BLE-only connection without a serial port will not work.

![Live board with clocks, twelve recorded half-moves, a memory download and the activity log from a simulated serial board](docs/images/capture.png)

*The live recording screenshots use a simulated DGT serial port. The other examples use the Opera Game and sample club positions.*

- **Start** with all pieces in the initial position. Relay detects rotation and standard or Chess960 setups. Check the first move in the activity log. Castle king first.
- **Finish** with checkmate or place the kings on the four central squares. Two light squares mean White won, two dark squares mean Black won, and mixed colors indicate a draw. You can enter the result afterward.
- **Play again** by resetting the pieces. Select **Swap players for next game** before the reset if you switch sides.
- **Stop & save** ends the session. Relay keeps a running PGN copy and a log of changed positions on disk. The app requests that macOS stay awake during recording. Keep the lid open.

## Recover stored games

Select **Live board → Read memory** or check **Read stored games before live capture**. Wait for the import count before playing. Relay saves the raw reply first and sends no memory erase command.

| Read from a board | Import an existing file |
| --- | --- |
| ![Connection dialog with board memory enabled](docs/images/connect.png) | ![Import dialog with a file picker and a PGN text field](docs/images/import.png) |

Already have a recording? Drop a UTF-8 PGN, DGT memory dump (`.bin`), Relay position log (`.jsonl`), LiveChess recorded game (`-pcr.json`), or a ZIP containing PGNs or LiveChess records into the window. Keep each file under 24 MB.

**When a move is missing**, Relay compares subsequent board positions with legal moves. A uniquely inferred two-move sequence is flagged. If the position remains ambiguous, the playable score can end early. Check **Needs review** and compare the flagged moves with your notes. Memory recovery needs a recognizable setup and can miss fragments. Identical scores with unknown player metadata can be treated as duplicates.

**If the cable comes out**, open the last verified position and choose **••• → Continue on board**. Match the physical pieces to the diagram. Relay waits for a match before continuing in a separate recording. The original score and its notes remain available.

## Review a game

Search by player, date, event or opening moves. Filter by result, make collections, mark favorites and export selected games together as PGN.

![Game library showing collections, favorites, result filters and a flagged score](docs/images/library.png)

Click any move to jump there. **Analyze game** runs Stockfish 17.1 Lite locally, starting near the position you're viewing. Click the graph to inspect a swing. Positive scores favor White. Analysis pauses during live recording.

![Annotated queen sacrifice with the full list of game notes and a mate in one evaluation](docs/images/notes.png)

**Try a line** lets you explore without changing the game. Choose **Save study** to keep a separate copy. **Update score** changes the main line, preserves a displaced continuation as a PGN variation and recalculates the result. Enter resignations and agreed draws again after changing the moves. The board follows the main line. Use **••• → Edit PGN** to inspect variations.

| Explore a continuation | Edit players and result |
| --- | --- |
| ![Separate board for trying moves and saving a study](docs/images/variation.png) | ![Game details with player, ratings, event, result, date and collection](docs/images/details.png) |

| Key | Action |
| --- | --- |
| ← / → | Step one half-move |
| Home / End | Jump to the start or finish |
| Space | Play or pause |
| F | Flip the board |
| Esc | Leave focus mode |

## Keep your games

<img align="right" width="280" alt="Settings for replay speed, engine depth, palette and backup" src="docs/images/settings.png">

Relay listens on the local loopback address. It stores your library under `~/Library/Application Support/Wrightec Relay/` on macOS. **Settings → Open recordings folder** opens it.

- `library.sqlite3` holds your scores, edits, notes, collections, preferences and analysis.
- `Recorded games/` contains PGNs from live capture. Use **Export PGN** for later edits.
- `captures/` contains position logs, raw memory replies and original imports.

**Download library backup** creates a ZIP with active PGNs, original scores, a database dump, an index and recordings. It excludes nested ZIPs. Reimporting the backup reads active PGNs only. To move everything, quit Relay and copy the entire data directory to a fresh profile on the destination computer.

<br clear="right">

## Scope and testing

Relay is for one player or a pair sharing one board. It has no tournament pairings, multi-board bus, public broadcast, remote clock control or online play. Clock readings are samples from the connected device. Verify timing manually if it matters.

Run the offline tests from the repository root with `python3 -B -m unittest discover -s tests -v`. They use an isolated temporary library.

For a hardware report, include the board model, firmware if known, connection type, macOS version, and the shortest move sequence that reproduces the issue. Avoid attaching private game libraries, raw logs or device identifiers.

## License

GPL-3.0-or-later for Relay. See [COPYING.txt](COPYING.txt) and [Credits.txt](Credits.txt) for the bundled components, their licenses and engine source. Relay is independent of Digital Game Technology.
