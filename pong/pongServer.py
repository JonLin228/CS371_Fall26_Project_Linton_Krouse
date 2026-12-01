# =================================================================================================
# Contributing Authors:	    Jonathan Linton, Rafe Krouse
# Email Addresses:          jgli228@uky.edu, rgkr224@uky.edu
# Date:                     2026-11-30
# Purpose:                  The Pong server. Accepts any number of clients and puts them into games of
#                           two players. For each game it moves the ball, keeps the score, and tells
#                           both players where everything is.
# Misc:                     Every message is one line of text: some values with spaces between them, and
#                           a newline at the end. TCP can split or merge messages, so the newline is
#                           what tells us where each one stops.
#
#                           How a client and the server talk to each other:
#                           1. The client connects. The server sends the game's setup info: which
#                              paddle the client got ("left" or "right"), and the screen's size.
#                                  side width height               for example: left 640 480
#                           2. Every frame, the client sends its update: where its paddle is, whether
#                              it wants to play again (1 or 0), and the sync number of the state it
#                              is showing.
#                                  paddleY again sync              for example: 215 0 482
#                           3. The server answers every update with the state of that client's game.
#                              ready is 1 if there are two players and 0 if not.
#                                  ready sync leftY rightY ballX ballY lScore rScore bounces
#                                                                  for example: 1 483 215 180 400 236 2 1 7
#                           Steps 2 and 3 repeat until the client leaves.
#
#                           How lag is handled:
#                           The server has the only copy of the ball, so the two players can't get out
#                           of sync. But a message takes time to arrive, so a player sees the ball
#                           slightly late. If we ignored that, the ball could go through a paddle that
#                           was in the right place on the player's own screen.
#                           So every time the ball moves, the game's sync number goes up by one. When
#                           the ball reaches a paddle, it waits until that player sends back the same
#                           number. That means the player's screen has shown the ball there, and that
#                           the paddle position we have is from that moment, so now we can be fair.
# =================================================================================================

import socket       # the network connections
import threading    # lets the server talk to many clients at once
import time         # keeps the ball moving at a steady speed

import pygame       # only used for its rectangles, the server doesn't open a window

from assets.code.helperCode import Ball, Paddle     # given in assignment

# ---- Settings -------------------------------------------------------------------------------
HOST = '0.0.0.0'    # Listen on every network this computer is connected to
PORT = 12345        # The port the players type into the client
TIMEOUT = 10        # A client that is silent for this many seconds is treated as gone

SCREEN_WIDTH = 640  # The size of the players' game windows, in pixels
SCREEN_HEIGHT = 480
FPS = 60            # How many times per second the ball moves
POINTS_TO_WIN = 5
# ---------------------------------------------------------------------------------------------


# One game between two players. There can be any number of these at the same time.
class Game:
    def __init__(self) -> None:
        # Author: Jonathan Linton, Rafe Krouse
        # Purpose: Sets up a new game that nobody has joined yet
        # Pre: None
        # Post: Both seats are free, and everything is where pongClient.py draws it at the start
        self.seats = {"left": False, "right": False}    # True if a player is using that side
        self.sync = 0                                   # Goes up by one every time the ball moves
        self.seen = {"left": 0, "right": 0}             # The last sync number each player has shown

        # Where the paddles are. Each rectangle is x, y, width, height, and y=215 is halfway down.
        self.paddles = {
            "left": Paddle(pygame.Rect(10, 215, 10, 50)),
            "right": Paddle(pygame.Rect(SCREEN_WIDTH - 20, 215, 10, 50)),
        }

        # The ball starts in the middle of the screen. -5 and 0 are how far it moves sideways and up or
        # down each frame, so it starts by moving straight left.
        self.ball = Ball(pygame.Rect(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, 5, 5), -5, 0)

        # The walls are a little wider than the screen, so the ball can't slip around their ends
        self.topWall = pygame.Rect(-10, 0, SCREEN_WIDTH + 20, 10)
        self.bottomWall = pygame.Rect(-10, SCREEN_HEIGHT - 10, SCREEN_WIDTH + 20, 10)

        # Set the score to 0-0 and everything else that starts over with each game
        self.reset()

    def reset(self) -> None:
        # Author: Jonathan Linton, Rafe Krouse
        # Purpose: Puts the game back to the start
        # Pre: The calling thread must be holding state_lock (or be creating this game)
        # Post: The score is 0-0, the ball is in the middle and nobody has asked to play again
        self.lScore = 0
        self.rScore = 0
        self.bounces = 0                                # Lets the clients know when to play the sound
        self.again = {"left": False, "right": False}    # True if that player has asked to play again
        self.ball.reset(nowGoing="left")

        # The ball moved (back to the middle), so this needs a new number. It never goes back to 0,
        # so that a late message from the last game can't be mistaken for one about this game.
        self.sync += 1

    def ready(self) -> bool:
        # Author: Jonathan Linton, Rafe Krouse
        # Purpose: Checks whether there are two players
        # Pre: The calling thread must be holding state_lock
        # Post: Returns True if both seats are taken
        return self.seats["left"] and self.seats["right"]

    def update(self) -> None:
        # Author: Given in assignment (in pongClient.py), moved here and changed by Jonathan Linton, Rafe Krouse
        # Purpose: Moves the game forward by one frame
        # Pre: The calling thread must be holding state_lock
        # Post: The ball has moved and any bounce or point was counted, unless there was a reason to wait
        # Don't play without two players
        if not self.ready():
            return

        # If someone has won, wait until both players want to play again
        if self.lScore >= POINTS_TO_WIN or self.rScore >= POINTS_TO_WIN:
            if self.again["left"] and self.again["right"]:
                self.reset()
            return

        # The only paddle the ball can hit is the one it is moving toward (xVel below 0 is left).
        # Checking only that one also keeps the ball from getting stuck inside a paddle.
        side = "left" if self.ball.xVel < 0 else "right"
        ball = self.ball.rect
        paddle = self.paddles[side].rect

        # If the ball has come as far as the paddle, find out whether the paddle is there to hit it
        if ball.left < paddle.right and ball.right > paddle.left:
            # Wait until that player's screen has shown the ball here (see the top of this file).
            # Returning without moving the ball means that we check again on the next frame.
            if self.seen[side] != self.sync:
                return

            # The paddle is where the player saw it, so now we can tell if the ball hits it. How far
            # from the paddle's center it hits decides the angle it bounces off at.
            if ball.colliderect(paddle):
                self.ball.hitPaddle(paddle.center[1])
                self.bounces += 1

        # If the ball hits a wall
        if ball.colliderect(self.topWall) or ball.colliderect(self.bottomWall):
            self.ball.hitWall()
            self.bounces += 1

        # Move the ball one step, and count that it moved
        self.ball.updatePos()
        self.sync += 1

        # If the ball makes it past the edge of the screen, the other player gets a point
        if ball.x > SCREEN_WIDTH:
            self.lScore += 1
            self.ball.reset(nowGoing="left")
        elif ball.x < 0:
            self.rScore += 1
            self.ball.reset(nowGoing="right")

    def get_state(self) -> list:
        # Author: Jonathan Linton, Rafe Krouse
        # Purpose: Collects everything a client needs to know to draw the game
        # Pre: The calling thread must be holding state_lock
        # Post: Returns a list that is ready to be sent, in the order shown at the top of this file
        return [
            int(self.ready()),              # 0 means the client should show "Waiting for opponent"
            self.sync,                      # The client sends this back once it is showing this state
            self.paddles["left"].rect.y,
            self.paddles["right"].rect.y,
            self.ball.rect.x,
            self.ball.rect.y,
            self.lScore,
            self.rScore,
            self.bounces,
        ]


# The list of games is shared by every client's thread. A thread must hold state_lock while it uses
# the list or any game in it, so that two threads can never change them at the same time.
games = []
state_lock = threading.Lock()


# ---- Messages -------------------------------------------------------------------------------
def send_line(sock: socket.socket, values: list) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Sends a list of values as one line of text, with spaces between the values
    # Pre: sock must be connected, and none of the values can have a space or a newline in it
    # Post: The line was sent, for example [215, 0, 482] as "215 0 482" and a newline
    line = " ".join(str(value) for value in values) + "\n"
    sock.sendall(line.encode())
# ---------------------------------------------------------------------------------------------


def take_seat() -> tuple:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Finds a game for a new player. Joins one where someone is waiting if there is one, and
    #          starts a new game if there isn't. This is what allows any number of clients.
    # Pre: The calling thread must not be holding state_lock
    # Post: Returns the game and the player's side ("left" or "right"), and that seat is taken
    with state_lock:
        # Look through every game for a free seat. A game in the list always has at least one player,
        # so a free seat means that someone is waiting there.
        for game in games:
            for player_id in ["left", "right"]:
                if not game.seats[player_id]:
                    game.seats[player_id] = True
                    return game, player_id

        # Every game is full (or there aren't any), so start a new one
        game = Game()
        game.seats["left"] = True
        games.append(game)
        return game, "left"


def leave_seat(game: Game, player_id: str) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Takes a player out of their game
    # Pre: take_seat returned this game and player_id, and the thread must not be holding state_lock
    # Post: The seat is free and the game is back at the start. If nobody is left in it, it is removed
    with state_lock:
        game.seats[player_id] = False
        game.reset()

        # Remove the game if that was the last player. Nobody can be using it anymore.
        if not game.seats["left"] and not game.seats["right"]:
            games.remove(game)


def relay_updates(conn: socket.socket, game: Game, player_id: str) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Receives one client's updates, saves each in its game, and replies with the game's state
    # Pre: conn must be a connected client socket, player_id must be the side it has in that game
    # Post: The client has disconnected. If it left in any other way, an exception is raised instead

    # makefile lets us read the socket one line at a time, like a text file. The loop waits for each
    # line to arrive, and ends by itself when the client disconnects.
    with conn.makefile("r") as reader:
        for line in reader:
            # "215 0 482" -> 215, 0 and 482. If it isn't three numbers, this raises an exception.
            paddle_y, again, sync = [int(value) for value in line.split()]

            # Save the update. The lock keeps the ball from moving while we are in the middle of this.
            with state_lock:
                game.paddles[player_id].rect.y = paddle_y
                game.again[player_id] = (again == 1)
                game.seen[player_id] = sync

                # Get the state now, so that we can let go of the lock before sending it
                snapshot = game.get_state()

            send_line(conn, snapshot)


def handle_client(conn: socket.socket, addr: tuple) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Takes care of one client from when it connects until it leaves. Each client has its own
    #          thread running this function.
    # Pre: conn must be a connected client socket
    # Post: The client has left, its seat is free for someone else, and its game is back at the start
    # Get this client a seat in a game, and wait in it until there is an opponent
    game, player_id = take_seat()

    try:
        # Receiving or sending now raises an error if nothing happens for this many seconds
        conn.settimeout(TIMEOUT)
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # no Nagle delay

        # Send the setup info (step 1 at the top of this file)
        print(f"Player {player_id.upper()} connected from {addr[0]}")
        send_line(conn, [player_id, SCREEN_WIDTH, SCREEN_HEIGHT])

        # Stay here for as long as the client is connected (steps 2 and 3)
        relay_updates(conn, game, player_id)
        print(f"Player {player_id.upper()} disconnected")
    except Exception as e:
        # The connection was lost, it was silent for too long, or it sent something wrong
        print(f"Player {player_id.upper()} disconnected: {e}")
    finally:
        # This runs no matter how the client left, so a seat can never stay taken by mistake
        leave_seat(game, player_id)
        conn.close()


def move_balls() -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Moves every game forward 60 times per second. This runs in its own thread, because the
    #          balls have to keep moving while the other threads wait for messages.
    # Pre: None
    # Post: Never returns, the thread ends when the program does
    next_frame = time.perf_counter()    # When the next frame is due, starting now
    while True:
        # Hold the lock while the balls move, so that no client's thread can change a game meanwhile
        with state_lock:
            for game in games:
                game.update()

        # Sleeping is never exact. So instead of always sleeping for the same time, we sleep until the
        # next frame is due. If one sleep is too long, the next one is shorter to make up for it.
        next_frame += 1 / FPS
        time.sleep(max(0, next_frame - time.perf_counter()))


def start_server() -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Binds the server socket, starts the ball thread, accepts clients, and starts a thread for each
    # Pre: PORT and HOST must be available and unblocked
    # Post: The server ran until Ctrl+C was pressed

    # create_server makes a TCP socket, binds it to the address and starts listening on it
    server = socket.create_server((HOST, PORT))

    # Stop waiting for a client once per second, then go right back to it. Without this, Ctrl+C does
    # nothing on Windows while the server is waiting.
    server.settimeout(1)
    print(f"Pong Server started on port {PORT}. Press Ctrl+C to stop it.")

    # A daemon thread doesn't keep the program running once the server is stopped
    threading.Thread(target=move_balls, daemon=True).start()

    # Keep accepting clients until Ctrl+C is pressed
    try:
        while True:
            # accept waits for a client to connect, and gives us a new socket for talking to it
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue    # Nobody connected within a second, so wait again

            # Give the client a thread of its own, and go right back to waiting for the next one
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()
    except KeyboardInterrupt:   # Ctrl+C was pressed
        print("Server stopped.")
    finally:
        server.close()


# Start the server, but only if this file was run directly
if __name__ == "__main__":
    start_server()
