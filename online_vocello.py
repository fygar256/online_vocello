#!/usr/bin/env python3
"""ネットワーク対戦オセロ (TCPポート9801 / pygame)

サーバ用・クライアント用の区別なく、同じプログラムを両方で起動します。
最初の画面で「サーバになる」か「クライアントになる」を1クリックで選びます。
  - サーバ: 黒(先手)。続けて盤面のマス数 n (6〜64) を入力し、ポート9801で待ち受け
  - クライアント: 白(後手)。入力欄のホストに接続 (既定 127.0.0.1)
盤面サイズはサーバが決め、接続時にクライアントへ通知されます。

使い方:  python3 online_vocello.py [接続先ホスト]
"""
import os
import queue
import socket
import sys
import threading

import pygame

PORT = 9801
N_MIN, N_MAX = 6, 64
N = 8          # 盤面のマス数 (set_size で変更)
CELL = 70      # 1マスのピクセル数 (set_size で変更)
BX = BY = 0    # 盤面左上の座標 (set_size で変更)
BOARD_PX = 560 # 盤面領域の一辺 (main で画面に合わせて決定)
MARGIN = 40
TOP = 90
W = MARGIN * 2 + BOARD_PX
H = TOP + BOARD_PX + MARGIN
EMPTY, BLACK, WHITE = 0, 1, 2
DIRS = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]

GREEN = (20, 120, 60)
DARK = (10, 70, 35)
BG = (30, 30, 36)
WHITE_C = (240, 240, 240)
BLACK_C = (15, 15, 15)
HINT = (240, 220, 80)
BTN = (60, 90, 160)
BTN_HOVER = (85, 120, 200)


def set_size(n):
    """盤面のマス数を n にし、マスの大きさと盤面の位置を決める。"""
    global N, CELL, BX, BY
    N = n
    CELL = BOARD_PX // N
    BX = (W - CELL * N) // 2
    BY = TOP + (BOARD_PX - CELL * N) // 2


# ---------------- ゲームロジック ----------------
def new_board():
    b = [[EMPTY] * N for _ in range(N)]
    h = N // 2
    b[h - 1][h - 1] = b[h][h] = WHITE
    b[h - 1][h] = b[h][h - 1] = BLACK
    return b


def flips(b, x, y, p):
    """(x,y)に p が置いたとき裏返る座標のリスト。置けなければ空。"""
    if b[y][x] != EMPTY:
        return []
    q = 3 - p
    out = []
    for dx, dy in DIRS:
        line = []
        cx, cy = x + dx, y + dy
        while 0 <= cx < N and 0 <= cy < N and b[cy][cx] == q:
            line.append((cx, cy))
            cx += dx
            cy += dy
        if line and 0 <= cx < N and 0 <= cy < N and b[cy][cx] == p:
            out += line
    return out


def valid_moves(b, p):
    return [(x, y) for y in range(N) for x in range(N) if flips(b, x, y, p)]


def count(b):
    c = {BLACK: 0, WHITE: 0}
    for row in b:
        for v in row:
            if v:
                c[v] += 1
    return c


# ---------------- ネットワーク ----------------
class Net:
    """受信スレッドで改行区切りメッセージを queue に積む。"""

    def __init__(self):
        self.sock = None
        self.inbox = queue.Queue()
        self.lock = threading.Lock()

    def host(self):
        def run():
            try:
                srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind(("", PORT))
                srv.listen(1)
                conn, _ = srv.accept()
                srv.close()
                self._start(conn)
            except OSError as e:
                self.inbox.put(("ERROR", str(e)))
        threading.Thread(target=run, daemon=True).start()

    def connect(self, host):
        def run():
            try:
                conn = socket.create_connection((host, PORT), timeout=10)
                conn.settimeout(None)
                self._start(conn)
            except OSError as e:
                self.inbox.put(("ERROR", str(e)))
        threading.Thread(target=run, daemon=True).start()

    def _start(self, conn):
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = conn
        self.inbox.put(("CONNECTED", ""))
        buf = b""
        try:
            while True:
                data = conn.recv(1024)
                if not data:
                    break
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    parts = line.decode("utf-8", "replace").strip().split(None, 1)
                    if parts:
                        self.inbox.put((parts[0], parts[1] if len(parts) > 1 else ""))
        except OSError:
            pass
        self.inbox.put(("CLOSED", ""))

    def send(self, text):
        with self.lock:
            if self.sock:
                try:
                    self.sock.sendall((text + "\n").encode())
                except OSError:
                    pass

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass


# ---------------- UI ----------------
def pick_font(size):
    for name in ("notosanscjkjp", "notosansjp", "ipagothic", "ipaexgothic", "takaopgothic",
                 "meiryo", "yugothic", "msgothic", "hiraginosans", "applegothic"):
        path = pygame.font.match_font(name)
        if path:
            return pygame.font.Font(path, size), True
    return pygame.font.Font(None, size), False


def main():
    global BOARD_PX, W, H
    pygame.init()
    # 盤面領域は画面に収まる範囲で大きく取る (64x64 でもマスが見えるように)
    info = pygame.display.Info()
    if info.current_w > 0 and info.current_h > 0:
        avail = min(info.current_w - MARGIN * 2, info.current_h - TOP - MARGIN - 100)
        BOARD_PX = max(560, min(avail, 1024))
    W = MARGIN * 2 + BOARD_PX
    H = TOP + BOARD_PX + MARGIN
    set_size(N)
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Othello  (TCP %d)" % PORT)
    font, ja = pick_font(26)
    big, _ = pick_font(40)
    clock = pygame.time.Clock()

    def T(j, e):
        return j if ja else e

    host_text = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    size_text = str(N)
    size_err = ""
    entry_size = pygame.Rect(W // 2 - 80, 230, 160, 50)
    btn_ok = pygame.Rect(W // 2 - 80, 310, 160, 56)
    btn_server = pygame.Rect(W // 2 - 160, 200, 320, 70)
    btn_client = pygame.Rect(W // 2 - 160, 300, 320, 70)
    entry = pygame.Rect(W // 2 - 160, 420, 320, 40)

    net = Net()
    # タイトル画像 (title.jpg)。なければタイトルを飛ばして menu から始める
    title_img = None
    try:
        img = pygame.image.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "title.jpg")).convert()
        k = min(W / img.get_width(), H / img.get_height())
        title_img = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
    except (pygame.error, FileNotFoundError):
        pass
    state = "title" if title_img else "menu"   # title / size / menu / waiting / playing / over / closed
    me = EMPTY
    board = new_board()
    turn = BLACK
    msg = ""
    hints = []
    board_surf = None

    def draw_text(s, f, color, center=None, topleft=None, topright=None):
        img = f.render(s, True, color)
        r = img.get_rect()
        if center:
            r.center = center
        if topleft:
            r.topleft = topleft
        if topright:
            r.topright = topright
        screen.blit(img, r)

    def refresh():
        """合法手と盤面画像を作り直す (盤面・手番・状態が変わったときに呼ぶ)。"""
        nonlocal hints, board_surf
        hints = valid_moves(board, me) if state == "playing" and turn == me else []
        s = pygame.Surface((CELL * N + 1, CELL * N + 1))
        s.fill(GREEN)
        lw = 2 if CELL >= 24 else 1
        for i in range(N + 1):
            pygame.draw.line(s, DARK, (i * CELL, 0), (i * CELL, CELL * N), lw)
            pygame.draw.line(s, DARK, (0, i * CELL), (CELL * N, i * CELL), lw)
        r = max(1, CELL // 2 - max(1, CELL // 12))
        for y in range(N):
            for x in range(N):
                v = board[y][x]
                if v:
                    col = BLACK_C if v == BLACK else WHITE_C
                    if CELL >= 8:
                        pygame.draw.circle(s, col, (x * CELL + CELL // 2, y * CELL + CELL // 2), r)
                    else:
                        pygame.draw.rect(s, col, (x * CELL + 1, y * CELL + 1, CELL - 1, CELL - 1))
        hr = max(1, min(6, CELL // 10))
        for x, y in hints:
            if CELL >= 8:
                pygame.draw.circle(s, HINT, (x * CELL + CELL // 2, y * CELL + CELL // 2), hr)
            else:
                pygame.draw.rect(s, HINT, (x * CELL + 1, y * CELL + 1, CELL - 1, CELL - 1))
        board_surf = s

    def advance():
        """手番交代。相手に手がなければ自動パス、両者なければ終局。"""
        nonlocal turn, state, msg
        nxt = 3 - turn
        if valid_moves(board, nxt):
            turn = nxt
            msg = ""
        elif valid_moves(board, turn):
            msg = T("パス: %sは置ける場所がありません" % ("黒" if nxt == BLACK else "白"),
                    "Pass: no moves for %s" % ("Black" if nxt == BLACK else "White"))
        else:
            state = "over"

    def place(x, y, p):
        for fx, fy in flips(board, x, y, p):
            board[fy][fx] = p
        board[y][x] = p
        advance()
        refresh()

    def start_game(n):
        nonlocal board, turn, msg, state
        set_size(n)
        board, turn, msg, state = new_board(), BLACK, "", "playing"
        refresh()

    def confirm_size():
        nonlocal state, size_err
        try:
            n = int(size_text)
        except ValueError:
            n = 0
        if N_MIN <= n <= N_MAX:
            set_size(n)
            size_err = ""
            state = "waiting"
            net.host()
        else:
            size_err = T("%d〜%d の整数を入力してください" % (N_MIN, N_MAX),
                         "Enter an integer from %d to %d" % (N_MIN, N_MAX))

    running = True
    while running:
        mouse = pygame.mouse.get_pos()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif state == "title":
                if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    state = "menu"
            elif state == "size":
                if ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        confirm_size()
                    elif ev.key == pygame.K_BACKSPACE:
                        size_text = size_text[:-1]
                    elif ev.unicode and ev.unicode.isdigit() and len(size_text) < len(str(N_MAX)):
                        size_text += ev.unicode
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and btn_ok.collidepoint(ev.pos):
                    confirm_size()
            elif state == "menu":
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_BACKSPACE:
                        host_text = host_text[:-1]
                    elif ev.unicode and ev.unicode.isprintable() and len(host_text) < 60:
                        host_text += ev.unicode
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    if btn_server.collidepoint(ev.pos):
                        # サーバだけが盤面サイズを入力する
                        me, state = BLACK, "size"
                    elif btn_client.collidepoint(ev.pos):
                        me, state = WHITE, "waiting"
                        net.connect(host_text.strip() or "127.0.0.1")
            elif state == "playing" and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if ev.pos[0] >= BX and ev.pos[1] >= BY:
                    x = (ev.pos[0] - BX) // CELL
                    y = (ev.pos[1] - BY) // CELL
                    if turn == me and 0 <= x < N and 0 <= y < N and flips(board, x, y, me):
                        place(x, y, me)
                        net.send("MOVE %d %d" % (x, y))
            elif state in ("over", "closed") and ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                running = False

        # 受信処理
        while True:
            try:
                kind, arg = net.inbox.get_nowait()
            except queue.Empty:
                break
            if kind == "CONNECTED":
                if me == BLACK:
                    # サーバの盤面サイズをクライアントへ通知してから開始
                    net.send("SIZE %d" % N)
                    start_game(N)
                # クライアントは SIZE を受け取ってから開始
            elif kind == "SIZE" and me == WHITE and state == "waiting":
                try:
                    n = int(arg)
                except ValueError:
                    n = 0
                if N_MIN <= n <= N_MAX:
                    start_game(n)
                else:
                    state = "closed"
                    msg = T("不正な盤面サイズ: ", "Invalid board size: ") + arg
                    net.close()
            elif kind == "ERROR":
                state = "closed"
                msg = T("接続エラー: ", "Connection error: ") + arg
                refresh()
            elif kind == "CLOSED":
                if state != "over":
                    state = "closed"
                    msg = T("相手との接続が切れました", "Disconnected from opponent")
                    refresh()
            elif kind == "MOVE" and state == "playing":
                try:
                    x, y = map(int, arg.split())
                    if turn != me and 0 <= x < N and 0 <= y < N and flips(board, x, y, turn):
                        place(x, y, turn)
                except ValueError:
                    pass

        # 描画
        screen.fill(BG)
        if state == "title":
            screen.blit(title_img, title_img.get_rect(center=(W // 2, H // 2)))
        elif state == "size":
            draw_text(T("ネットワーク対戦オセロ", "Network Othello"), big, WHITE_C, center=(W // 2, 100))
            draw_text(T("盤面のマス数 n を入力 (%d〜%d)" % (N_MIN, N_MAX),
                        "Board size n (%d-%d)" % (N_MIN, N_MAX)),
                      font, (200, 200, 200), center=(W // 2, 190))
            pygame.draw.rect(screen, (245, 245, 245), entry_size, border_radius=6)
            draw_text(size_text + "|", big, BLACK_C, center=entry_size.center)
            pygame.draw.rect(screen, BTN_HOVER if btn_ok.collidepoint(mouse) else BTN, btn_ok, border_radius=10)
            draw_text("OK", font, WHITE_C, center=btn_ok.center)
            if size_err:
                draw_text(size_err, font, (255, 160, 160), center=(W // 2, 460))
        elif state == "menu":
            draw_text(T("ネットワーク対戦オセロ", "Network Othello"), big, WHITE_C, center=(W // 2, 100))
            draw_text("TCP port %d" % PORT, font, (180, 180, 180), center=(W // 2, 150))
            for r, label in ((btn_server, T("サーバになる (黒・先手)", "Be SERVER (Black)")),
                             (btn_client, T("クライアントになる (白)", "Be CLIENT (White)"))):
                pygame.draw.rect(screen, BTN_HOVER if r.collidepoint(mouse) else BTN, r, border_radius=10)
                draw_text(label, font, WHITE_C, center=r.center)
            draw_text(T("接続先ホスト (クライアント用):", "Host to connect (client):"),
                      font, (200, 200, 200), center=(W // 2, 400))
            pygame.draw.rect(screen, (245, 245, 245), entry, border_radius=6)
            draw_text(host_text + "|", font, BLACK_C, topleft=(entry.x + 10, entry.y + 8))
        elif state == "waiting":
            if me == BLACK:
                s = T("クライアントの接続を待っています… (port %d)" % PORT,
                      "Waiting for a client... (port %d)" % PORT)
            else:
                s = T("サーバに接続中…", "Connecting to server...")
            draw_text(s, font, WHITE_C, center=(W // 2, H // 2))
        elif board_surf is None:
            draw_text(msg, font, HINT, center=(W // 2, H // 2))
        else:
            screen.blit(board_surf, (BX, BY))
            cnt = count(board)
            mine = T("あなたは", "You are ") + (T("黒", "Black") if me == BLACK else T("白", "White"))
            draw_text(mine + "  (%dx%d)" % (N, N), font, WHITE_C, topleft=(MARGIN, 15))
            draw_text("%s %d  -  %s %d" % (T("黒", "B"), cnt[BLACK], T("白", "W"), cnt[WHITE]),
                      font, WHITE_C, topright=(W - MARGIN, 15))
            if state == "playing":
                s = T("あなたの番です", "Your turn") if turn == me else T("相手の番です", "Opponent's turn")
            elif state == "over":
                if cnt[BLACK] == cnt[WHITE]:
                    s = T("引き分け", "Draw")
                else:
                    win = BLACK if cnt[BLACK] > cnt[WHITE] else WHITE
                    s = T("あなたの勝ち！", "You win!") if win == me else T("あなたの負け", "You lose")
                s += T("  (Escで終了)", "  (Esc to quit)")
            else:
                s = msg
            draw_text(s, font, HINT, topleft=(MARGIN, 50))
            if msg and state == "playing":
                draw_text(msg, font, (255, 160, 160), topleft=(MARGIN, H - 32))
        pygame.display.flip()
        clock.tick(30)

    net.close()
    pygame.quit()


if __name__ == "__main__":
    main()
