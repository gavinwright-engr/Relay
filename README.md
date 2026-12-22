# <img src="web/mark.svg" width="33" alt=""> Relay

Play on your DGT e-Board. Relay saves the score on your Mac and gets it ready for Chess.com Game Review or a Lichess study.

[Download for Mac](https://github.com/gavinwright-engr/Relay/archive/refs/heads/main.zip) · [Get started](#get-started) · [Record](#record-a-session) · [Review online](#review-online) · [Recovery](#recover-stored-games)

![Relay showing two simulated games with the last moves highlighted](docs/images/boards.png)

**Early release · One board · macOS**  
Tested with saved DGT recordings, an emulated serial board and simulated online responses. Real-board USB and Bluetooth verification and live account testing are still needed. Try a short game before relying on Relay for an important session.

## Get started

1. Download the ZIP and extract it. Double-click **Install Relay.command**.
2. Choose **Install** for `/Applications/Relay.app` or **Just Me** for `~/Applications/Relay.app`. The installer builds Relay, opens it and shows the installed app in Finder.
3. Launch **Relay** directly from Applications from now on. Choose **Record live** before playing or **Read memory** afterward. You can also drag a PGN into the window.

Relay runs in a Mac window with its own Dock icon. The recorder runs locally and quits with the app. Choose **Stop & save** before quitting. Only an explicit online review or sign-in opens your web browser.

The source installer uses Terminal once and requires macOS 13 or later, Apple’s Command Line Tools and Python 3.9 or newer. It builds and signs the app locally. This distribution is not notarized. If Finder blocks the script, review the source before deciding whether to use **System Settings → Privacy & Security → Open Anyway**. The existing Relay library stays in place during upgrades.

The Python libraries, fonts, chess pieces and single-threaded Stockfish engine are bundled. Offline recording requires no account.

### Update and recover games on macOS

After play, keep the board powered and connect it by USB. From a trusted checkout of this repository, run `/usr/bin/python3 -I -B mac/update.py` in Terminal. This builds Relay locally without changing Gatekeeper settings. The updater asks before stopping a running desktop copy. If prompted, select only your DGT serial port.

The updater backs up your existing database before it reads the board. It checks the recovered PGN against the saved moves, then installs Relay in its existing location. Recovery folders are private to your Mac under `~/Library/Application Support/Wrightec Relay/`. The PGN may include player names and annotations. A successful installation alone does not establish that the board replied. Check the import count and final move. If recovery failed, leave the board powered and retry **Read memory**. No games are erased from the board.

## Record a session

Check the Relay window title while playing. **Recording** shows the saved half-move count. Check that it advances after a move. **Reading memory** is a one-time download. When every recovered score already exists, Relay says **Already up to date** and leaves those games in the library.

Close LiveChess and any other recorder. Connect the board by USB data cable or pair it with macOS over Bluetooth Classic. In **Record live**, choose its serial port and start recording. A BLE-only connection without a serial port will not work.

Leave **Record automatically** checked to remember that port after Relay verifies the board. While Relay is running, the next detected reconnection opens the live view and starts recording. Explicitly stopping keeps the board idle until you reconnect or start manually. You can forget the port in Settings. If macOS keeps a paired Bluetooth port visible while the board is off, use **Record live** to reconnect manually.

![Live board with clocks, automatic local saving, the latest move and a Stop and save button](docs/images/capture.png)

*The live recording screenshots use a simulated DGT serial port. The other examples use the Opera Game and sample club positions.*

- **Start** with all pieces in the initial position. Relay detects rotation and standard or Chess960 setups. Check the first move in the activity log. Castle king first.
- **Finish** with checkmate or place the kings on the four central squares. Two light squares mean White won, two dark squares mean Black won, and mixed colors indicate a draw. For a resignation, you can also use **Edit → Result** on the saved game and select the winner. In the full editor, **Termination** lets you describe how the game ended.
- **Dates** appear as YYYY-MM-DD on recordings and in the game editors. Search accepts either hyphens or dots. PGN files use YYYY.MM.DD. Clear the date to mark a game undated.
- **Play again** by resetting the pieces. Open **••• → Swap players for next game** before the reset if you switch sides.
- **Stop & save** ends the session. Relay keeps a running PGN copy and a log of changed positions on disk. The app requests that macOS stay awake during recording. Keep the lid open.

### Export individual games and start live view

With Relay installed, run `/usr/bin/python3 -I -B mac/live.py` from the repository root on your Mac. This opens the installed app, reuses a running recording or starts a new one, and remembers the selected board after it responds. Select your DGT if prompted. From Home the live view opens when recording starts. If already recording, choose **View live board**. Wait for the half-move count to advance.

Each run makes a separate folder in `~/Library/Application Support/Wrightec Relay/Individual games/` with one PGN for each nonempty game outside Trash. These private snapshots include any saved names and notes. New moves continue to save in **Recorded games**. Reset to the full starting position between games. This command never stops an ongoing recording or clears the board.

## Edit a session

**Recordings → Timeline** opens a continuous view across a range of game numbers, including undated scores. Use **Edit session** for the last session or select individual entries in **All games**. The usual recording and export flow stays available without opening the editor.

![One continuous timeline with a board, move list and game boundaries](docs/images/timeline.png)

- Use the slider or arrow keys to step through moves. Each game has a colored section sized by its number of positions. Click a section to jump to its start. Its move list uses the same color. Splitting or joining games updates the timeline immediately.
- Choose **Split here** after the last move of a game. Start the next section from the standard setup or the current position. **Join previous** removes a boundary and checks the combined moves.
- For a correction, select the move, choose **Change move**, then click the piece and destination. **Insert** adds a move after the selected position. The later moves stay in the list. Repair or delete any illegal continuation before saving.
- **Exclude game** leaves a section out of this session. The trim icon removes the rest of the current section from the draft. Undo and redo are available until you save or leave.
- **Save session** keeps originals and creates separate library entries for changed lines, with a local ZIP. It reuses unchanged source games. Check the result and player names on edited sections. The Home screen offers a separate Chess.com tab for each saved game. Edits are in memory until saved.

### Inspect the sensor log

Choose **Timeline → Board recording** or use the activity icon in the editor. Relay estimates the games from starting setups and legal move sequences. A missed reset needs a recognizable opening and a legal continuation. Click a colored section to select a game, or choose **All estimated games**. Width follows the number of sensor frames. Gray gaps are unassigned. Amber stripes flag inferred starts, reconstructed moves, uncertain endings or short fragments.

Step through the raw board changes, including temporary positions while pieces are in hand. Use **Next setup**, **Mark start** and **Mark end**, then edit the range or append it to the current draft. Only legal moves can become PGN. Unmatched positions stay in the original capture.

![Raw board recording with range controls](docs/images/recording.png)

A midgame start needs the correct side to move, with White at the bottom. The app assumes no castling or en passant rights for a midgame start. Memory file times indicate download time. A PGN alone cannot recover sensor changes.

To update an existing installation with the board disconnected, run `/usr/bin/python3 -IB mac/update.py --app-only` from a trusted checkout. The updater makes a local database backup before installation.

## Review online

**Stop & save** shows one board per game. Gold marks the last saved move. Click a board to open its final position. **Check score** marks uncertain moves or boundaries. Relay replays the log after play. If a standard reset was missed, it looks for a fresh opening position followed by a legal continuation. It keeps the original recording. Board memory without a date stays undated.

Relay saves individual PGNs and a verified ZIP under **Sessions** in its local support folder. Use the download icon beside **Last session** to reveal a fresh copy in Finder. The ZIP includes any saved names and notes.

**Open in Chess.com** sends each last-session score to a separate Analysis tab. To choose a different group, use **All games**, select the boards and click **Chess.com tabs**. Relay uses a new Chrome window when installed or asks Safari to create tabs. Safari may ask for Automation access. The links contain moves and results, omit names and notes, and may stay in browser history. The board may start on move one. Check the move list or use **Last Move**. Saving to a collection remains a separate action.

To update and open only a specific day’s recorded games, run `/usr/bin/python3 -IB mac/update.py --analysis-date YYYY-MM-DD` from a trusted checkout. This command opens the analysis tabs immediately and reveals the ZIP. It skips the serial download and excludes undated games.

**Individual review.** For an older recording, use **Review** on the home screen. Edit the players and result if needed. Session arrows let you step through several games. **Edit → Reverse previous pair** switches sides for a rematch.

| Chess.com | Lichess |
| --- | --- |
| ![Chess.com review options in an earlier build](docs/images/finish.png) | ![Connect Lichess to choose a study](docs/images/lichess.png) |

### Chess.com

Choose **Open game on Chess.com** to load the previewed PGN directly in [Analysis](https://www.chess.com/analysis). Select **Game Review** or **Save** and choose a [Game Collection](https://support.chess.com/en/articles/13557248-how-do-i-use-game-collections). The analysis link includes the moves and any names you explicitly enable. It can appear in browser history. Treat it like the PGN itself.

If the link is too long or the site stops accepting it, use the copy option and paste the PGN into Analysis, then select **Load**. A remembered collection also has a separate **Copy PGN & open collection** action for **Add Games**. Saving to a collection still happens on Chess.com.

### Lichess

Select **Connect Lichess** and approve study read and write access. Choose a study you own or create a private one. **Save chapter & open study** imports a game and opens the returned chapter for analysis. A newly created study also contains the initial empty chapter Lichess provides. Relay remembers confirmed exports locally to avoid duplicating a chapter on a repeat click. If you change the exported score, saving again makes a new chapter. The sign-in token lives in memory until you disconnect or quit. Manage grants at [Lichess](https://lichess.org/account/oauth/app).

### Before sharing

Online review includes the played line, result and any required starting position. Player names are off by default. Comments, clocks, ratings, dates, event names and variations stay local. Check **Preview PGN** and the destination's visibility. Existing studies and collections can be public. [Lichess imports outside studies](https://lichess.org/paste) are public. **Export PGN** in the score editor produces a full local file that can include private notes.

## Recover stored games

If you played on a powered board away from Relay, connect it afterward and select **Read memory**. Relay saves the raw reply, imports the scores and disconnects. During live monitoring the same button reads stored games without ending the session. Wait for retrieval before playing. Relay sends no erase command.

| Connect for live play | Import an existing file |
| --- | --- |
| ![Connection dialog with automatic recording enabled](docs/images/connect.png) | ![Import dialog with a file picker and a PGN text field](docs/images/import.png) |

Already have a recording? Drop a UTF-8 PGN, DGT memory dump (`.bin`), Relay position log (`.jsonl`), LiveChess recorded game (`-pcr.json`), or a ZIP containing PGNs or LiveChess records into the window. Keep each file under 24 MB.

**When a move is missing**, Relay compares subsequent board positions with legal moves. A uniquely inferred two-move sequence is flagged. If the position remains ambiguous, the playable score can end early. Check **Needs review** and compare the flagged moves with your notes. Memory recovery needs a recognizable setup and can miss fragments. Identical scores with unknown player metadata can be treated as duplicates.

**If the cable comes out**, open the last verified position and choose **••• → Continue on board**. Match the physical pieces to the diagram. Relay waits for a match before continuing in a separate recording. The original score and its notes remain available.

## Optional local tools

Click a recording title or choose **Open score** for a local board, editing and Stockfish analysis.

![Review of the Opera Game after White castles long](docs/images/review.png)

In **All games**, search by player, date, event or opening moves. Filter by result, make collections, mark favorites and export selected games together as PGN.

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

Run the offline tests from the repository root with `python3 -B -m unittest discover -s tests -v` and `node tests/handoff.js`. They use a temporary library and offline fixtures for Lichess. The tests never publish games.

For a hardware report, include the board model, firmware if known, connection type, macOS version, and the shortest move sequence that reproduces the issue. Avoid attaching private game libraries, raw logs or device identifiers.

## License

GPL-3.0-or-later for Relay. See [COPYING.txt](COPYING.txt) and [Credits.txt](Credits.txt) for the bundled components, their licenses and engine source. Relay is independent of Digital Game Technology.
