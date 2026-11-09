# =================================================================================================
# Contributing Authors:	    Jonathan Linton, Rafe Krouse
# Email Addresses:          jgli228@uky.edu, rgkr224@uky.edu
# Date:                     2026-11-02
# Purpose:                  The Pong server. Accepts two clients, gives each a paddle side, and
#                           relays paddle positions, the ball position and the score between them.
# Misc:
# =================================================================================================

import socket
import threading
import pickle
# Use this file to write your server logic
# You will need to support at least two clients
# You will need to keep track of where on the screen (x,y coordinates) each paddle is, the score 
# for each player and where the ball is, and relay that to each client
# I suggest you use the sync variable in pongClient.py to determine how out of sync your two
# clients are and take actions to resync the games

# Server Config.
HOST = '0.0.0.0'
PORT = 12345

clients = []
game_state = {
  "paddle_y": 215, #placeholder position for paddle
  "ball_x": 320,
  "ball_y": 240,
  "lScore": 0, 
  "rScore": 0,
  "sync": 0
}
state_lock = threading.Lock()

def handle_client(conn, player_id, opponent_conn_ref):
  """Handles communication with an individual connected client."""
  global game_state
  try:
    while True:
      data = conn.recv(4096)
      if not data:
        break
        client_data = pickle.loads(data)

        with state_lock:
          # update game state params. from client's input
          game_state["paddle_y"] = client_data.get("paddle_y", 215)
          # if client's sync number is ahead, update shared state
          if client_data.get("sync", 0) >= game_state["sync"]:
                    game_state["sync"] = client_data.get("sync", 0)
                    game_state["lScore"] = client_data.get("lScore", game_state["lScore"])
                    game_state["rScore"] = client_data.get("rScore", game_state["rScore"])
                    game_state["ball_x"] = client_data.get("ball_x", game_state["ball_x"])
                    game_state["ball_y"] = client_data.get("ball_y", game_state["ball_y"])
        # relay updated state back to the client, to update opponent's position
        with state_lock:
          packet = pickle.dumps(game_state)
        conn.sendall(packet)


  except Exception as e:
    print(f"Connection error with player {player_id}: {e}")
  finally:
    conn.close()

def start_server():
  server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
  # allow immediate reuse of port after stopping the server
  server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
  server.bind((HOST, PORT))
  server.listen(2)
  print(f"Pong Server started on port {PORT}. Waiting for 2 players to connect...")

  while len(clients) < 2:
    conn, addr = server.accept()
    player_id = "left" if len(clients) == 0 else "right"
    clients.append((conn, player_id))
    print(f"Player {player_id.upper()} connected from {addr}")

    # send initial screen setup and player assignment to the connected client
    init_data = {
      "screenWidth": 640,
      "screenHeight": 480,
      "playerPaddle": player_id
    }
    conn.sendall(pickle.dumps(init_data))

  print("Both players connected, Starting game relay threads...")

  # Start a thread for each client
  threads = []
  for i, (conn, player_id) in enumerate(clients):
    opponent_conn = clients[1 - i][0] # reference to other players connectiton
    t = threading.Thread(target=handle_client, args=(conn, player_id, opponent_conn))
    t.start()
    threads.append(t)

  for t in threads:
    t.join()

if __name__ == "__main__":
  start_server()
