# =================================================================================================
# Contributing Authors:	    Jonathan Linton, Rafe Krouse
# Email Addresses:          jgli228@uky.edu, rgkr224@uky.edu
# Date:                     2026-11-02
# Purpose:                  The Pong server. Accepts two clients, gives each a paddle side, and
#                           relays paddle positions, the ball position and the score between them.
# Misc:                     Messages are length-prefixed JSON so TCP can never merge or split them.
# =================================================================================================

import json
import socket
import struct
import threading

HOST = '0.0.0.0'
PORT = 12345

SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480

game_state = {
    "left_paddle_y": 215,
    "right_paddle_y": 215,
    "ball_x": 320,
    "ball_y": 240,
    "lScore": 0,
    "rScore": 0,
}
state_lock = threading.Lock()


# ---- Message framing ------------------------------------------------------------------------
def send_msg(sock: socket.socket, obj: dict) -> None:
    data = json.dumps(obj).encode("utf-8")
    sock.sendall(struct.pack("!I", len(data)) + data)


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def recv_msg(sock: socket.socket) -> dict:
    length = struct.unpack("!I", recv_exact(sock, 4))[0]
    return json.loads(recv_exact(sock, length).decode("utf-8"))
# ---------------------------------------------------------------------------------------------


def handle_client(conn: socket.socket, player_id: str) -> None:
    """Receives one client's update, merges it into the shared state, replies with the state."""
    try:
        while True:
            client_data = recv_msg(conn)

            with state_lock:
                if player_id == "left":
                    # The left player is authoritative for the ball and the score.
                    game_state["left_paddle_y"] = client_data.get("paddle_y", game_state["left_paddle_y"])
                    game_state["ball_x"] = client_data.get("ball_x", game_state["ball_x"])
                    game_state["ball_y"] = client_data.get("ball_y", game_state["ball_y"])
                    game_state["lScore"] = client_data.get("lScore", game_state["lScore"])
                    game_state["rScore"] = client_data.get("rScore", game_state["rScore"])
                else:
                    game_state["right_paddle_y"] = client_data.get("paddle_y", game_state["right_paddle_y"])
                snapshot = dict(game_state)

            send_msg(conn, snapshot)
    except Exception as e:
        print(f"Player {player_id} disconnected: {e}")
    finally:
        conn.close()


def start_server() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(2)
    print(f"Pong Server started on port {PORT}. Waiting for 2 players to connect...")

    clients = []
    while len(clients) < 2:
        conn, addr = server.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # no Nagle delay
        player_id = "left" if len(clients) == 0 else "right"
        clients.append((conn, player_id))
        print(f"Player {player_id.upper()} connected from {addr}")
        if len(clients) == 1:
            print("Waiting for Player 2 to join...")

    print("Both players connected! Sending initial game configs...")
    for conn, player_id in clients:
        send_msg(conn, {
            "screenWidth": SCREEN_WIDTH,
            "screenHeight": SCREEN_HEIGHT,
            "playerPaddle": player_id,
        })

    print("Starting game relay threads...")
    threads = []
    for conn, player_id in clients:
        t = threading.Thread(target=handle_client, args=(conn, player_id), daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join()
    server.close()


if __name__ == "__main__":
    start_server()
