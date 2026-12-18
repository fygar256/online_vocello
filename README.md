# Online Vocello — Network Othello

![title](title.jpg)

A network Othello (Reversi) game for two players, written in Python with pygame.
Two players connect over TCP: one acts as the **server** (Black, moves first) and the other as the **client** (White, moves second).
The same program is used on both sides — you just choose your role at startup.

## Features

- **Network play** over TCP port **9801**
- **Configurable board size** from **6×6 up to 64×64** (chosen by the server)
- **One program for both roles** — pick server or client with a single click
- **Bilingual UI** — Japanese when a Japanese font is available, English otherwise
- **Automatic pass** when a player has no legal moves, and automatic game-over detection
- Legal moves are highlighted on your turn
- The board scales to fit your screen

## Requirements

- Python 3
- pygame

```sh
pip install pygame
```

## Usage

```sh
python3 online_vocello.py [host]
```

`host` is the server address the client connects to (default: `127.0.0.1`).
It can also be typed in on the menu screen.

### Server (Black, first player)

1. Click **"Be SERVER (Black)"**.
2. Enter the board size `n` (6–64) and press Enter or click **OK**.
3. Wait for the client to connect on port 9801.

### Client (White, second player)

1. Enter the server's host name or IP address in the host field.
2. Click **"Be CLIENT (White)"**.
3. The board size is received from the server automatically when the connection is made.

### Playing

- Click a highlighted square to place your piece.
- When a player has no legal move, their turn is passed automatically.
- The game ends when neither player can move; the player with more pieces wins.
- Press **Esc** to quit after the game ends or the connection is closed.

## Protocol

Messages are newline-terminated text over a single TCP connection.

| Message      | Direction        | Meaning                                  |
|--------------|------------------|------------------------------------------|
| `SIZE n`     | server → client  | Board size, sent right after connecting  |
| `MOVE x y`   | both directions  | A piece placed at column `x`, row `y`    |

## Notes

- Make sure TCP port 9801 is open on the server's firewall when playing across machines.
- With an odd `n`, the four starting pieces are placed slightly off-center (half a square toward the upper-left).

## Article

Japanese article (Zenn): <https://zenn.dev/fygar256/articles/623ed8e1309837>
