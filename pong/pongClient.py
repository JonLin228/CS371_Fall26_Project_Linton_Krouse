# =================================================================================================
# Contributing Authors:	    Jonathan Linton, Rafe Krouse
# Email Addresses:          jgli228@uky.edu, rgkr224@uky.edu
# Date:                     2026-11-02
# Purpose:                  The Pong client. Connects to the server, runs the game window, sends
#                           this player's paddle position and draws the game state it receives.
# Misc:                     Messages are length-prefixed JSON. A background thread reads the
#                           socket so the game loop never blocks and never falls behind.
# =================================================================================================

import json # added to save game states
import pygame
import tkinter as tk
import sys
import socket
import struct # added to use alongside json
import threading # added because we use threads

from assets.code.helperCode import *


# Added: Message framing and background networking thread------------------------------
def send_msg(sock: socket.socket, obj: dict) -> None:
# Author: Jonathan Linton, Rafe Krouse
# Purpose: Serializes a dictionary to JSON, adds a 4-byte length prefix, and sends it over the socket.
# Pre: sock must be active, connected socket; obj must be a JSON-serializable dictionary
# Post: The length-prefixed byte stream is transmitted to the remote socket
    data = json.dumps(obj).encode("utf-8")
    sock.sendall(struct.pack("!I", len(data)) + data)


def recv_exact(sock: socket.socket, n: int) -> bytes:
# Author: Jonathan Linton, Rafe Krouse
# Purpose: Reads exactly n bytes from a socket stream to prevent partial frame reads
# Pre: sock must be an active socket connection; n must be a positive integer
# Post: Returns exactly n bytes of raw data read from the socket stream
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connection closed")
        buf += chunk
    return buf


def recv_msg(sock: socket.socket) -> dict:
# Author: Jonathan Linton, Rafe Krouse
# Purpose: Receives a length-prefixed JSON message from the socket
# Pre: sock must be an active socket connection
# Post: Returns the decoded dictionary object sent by the remote host
    length = struct.unpack("!I", recv_exact(sock, 4))[0]
    return json.loads(recv_exact(sock, length).decode("utf-8"))


def receiverThread(client: socket.socket, shared: dict, lock: threading.Lock) -> None:
    """Continuously reads server messages and keeps only the newest state."""
# Author: Jonathan Linton, Rafe Krouse
# Purpose: Continuously reads incoming server messages in a background thread and updates shared state
# Pre: client must be a connected socket, shared must be a shared dictionary, lock must be a threading Lock
# Post: Continuously updates the shared dictionary with the newest game state or sets the disconnected flag
    while True:
        try:
            msg = recv_msg(client)
        except Exception:
            with lock:
                shared["disconnected"] = True
            return
        with lock:
            shared.update(msg)
# ---------------------------------------------------------------------------------------------

# given in assignment--------------------------------------------------------------------------
def playGame(screenWidth: int, screenHeight: int, playerPaddle: str, client: socket.socket) -> None:
    # Pygame inits
    pygame.mixer.pre_init(44100, -16, 2, 2048)
    pygame.init()

    # Constants
    WHITE = (255, 255, 255)
    clock = pygame.time.Clock()
    scoreFont = pygame.font.Font("./assets/fonts/pong-score.ttf", 32)
    winFont = pygame.font.Font("./assets/fonts/visitor.ttf", 48)
    pointSound = pygame.mixer.Sound("./assets/sounds/point.wav")
    bounceSound = pygame.mixer.Sound("./assets/sounds/bounce.wav")

    # Display objects
    screen = pygame.display.set_mode((screenWidth, screenHeight))
    #winmessage got moved because we ran into connection problems where the score would stop updating
    topWall = pygame.Rect(-10, 0, screenWidth + 20, 10)
    bottomWall = pygame.Rect(-10, screenHeight - 10, screenWidth + 20, 10)
    centerLine = []
    for i in range(0, screenHeight, 10):
        centerLine.append(pygame.Rect((screenWidth / 2) - 5, i, 5, 5))

    # Paddle properties and init
    paddleHeight = 50
    paddleWidth = 10
    paddleStartPosY = (screenHeight / 2) - (paddleHeight / 2)
    leftPaddle = Paddle(pygame.Rect(10, paddleStartPosY, paddleWidth, paddleHeight))
    rightPaddle = Paddle(pygame.Rect(screenWidth - 20, paddleStartPosY, paddleWidth, paddleHeight))

    ball = Ball(pygame.Rect(screenWidth / 2, screenHeight / 2, 5, 5), -5, 0)

    if playerPaddle == "left":
        opponentPaddleObj = rightPaddle
        playerPaddleObj = leftPaddle
    else:
        opponentPaddleObj = leftPaddle
        playerPaddleObj = rightPaddle

    lScore = 0
    rScore = 0
    # sync was also giving connection and lag issues
    # instead we used a background "daemon receiver thread" called receiverThread
    # combined with length-prefixed JSON message framing
    # this gave the game a dedicated background thread that continuously reads the socket
    # using recv_msg() without letting network latency freeze or lag the main Pygame render loop
#---------------------------------------------------------------------------------------------

# Added: Initialize and start background receiver daemon thread-------------------------------
    shared = {}
    lock = threading.Lock()
    threading.Thread(target=receiverThread, args=(client, shared, lock), daemon=True).start()
#---------------------------------------------------------------------------------------------
    
# given in assignment ------------------------------------------------------------------------
    while True:
        # Wiping the screen
        screen.fill((0, 0, 0))

        # Getting keypress events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_DOWN:
                    playerPaddleObj.moving = "down"
                elif event.key == pygame.K_UP:
                    playerPaddleObj.moving = "up"
            elif event.type == pygame.KEYUP:
                playerPaddleObj.moving = ""

        # Move only the local player's paddle (the opponent's comes from the server)
        if playerPaddleObj.moving == "down":
            if playerPaddleObj.rect.bottomleft[1] < screenHeight - 10:
                playerPaddleObj.rect.y += playerPaddleObj.speed
        elif playerPaddleObj.moving == "up":
            if playerPaddleObj.rect.topleft[1] > 10:
                playerPaddleObj.rect.y -= playerPaddleObj.speed
#---------------------------------------------------------------------------------------------

# Added: Fetch the latest shared state from the background thread safely-----------------------
        # Apply the latest server state
        with lock:
            state = dict(shared)

        if state.get("disconnected"):
            pygame.quit()
            print("Lost connection to the server.")
            sys.exit()

        if playerPaddle == "left":
            opponentPaddleObj.rect.y = state.get("right_paddle_y", opponentPaddleObj.rect.y)
        else:
            opponentPaddleObj.rect.y = state.get("left_paddle_y", opponentPaddleObj.rect.y)
            # Player 2 does not run physics: ball and score come from the server
            ball.rect.x = state.get("ball_x", ball.rect.x)
            ball.rect.y = state.get("ball_y", ball.rect.y)
            newL = state.get("lScore", lScore)
            newR = state.get("rScore", rScore)
            if newL != lScore or newR != rScore:
                pointSound.play()
            lScore, rScore = newL, newR
#----------------------------------------------------------------------------------------------

# given in assignment -------------------------------------------------------------------------

        # If the game is over, display win message
        if lScore > 4 or rScore > 4:
            winText = "Player 1 Wins! " if lScore > 4 else "Player 2 Wins! "
            textSurface = winFont.render(winText, False, WHITE, (0, 0, 0))
            textRect = textSurface.get_rect()
            textRect.center = ((screenWidth / 2), screenHeight / 2)
            screen.blit(textSurface, textRect)
        else:
#----------------------------------------------------------------------------------------------

# Added: Player 1 ownership of physics to prevent desyncs, the rest was given------------------
            # ==== Ball Logic =================================================================
            if playerPaddle == "left":
                ball.updatePos()

                if ball.rect.x > screenWidth:
                    lScore += 1
                    pointSound.play()
                    ball.reset(nowGoing="left")
                elif ball.rect.x < 0:
                    rScore += 1
                    pointSound.play()
                    ball.reset(nowGoing="right")

                if ball.rect.colliderect(playerPaddleObj.rect):
                    bounceSound.play()
                    ball.hitPaddle(playerPaddleObj.rect.center[1])
                elif ball.rect.colliderect(opponentPaddleObj.rect):
                    bounceSound.play()
                    ball.hitPaddle(opponentPaddleObj.rect.center[1])

                if ball.rect.colliderect(topWall) or ball.rect.colliderect(bottomWall):
                    bounceSound.play()
                    ball.hitWall()

            pygame.draw.rect(screen, WHITE, ball)
            # ==== End Ball Logic =============================================================
#----------------------------------------------------------------------------------------------

# Added: Send local paddle and authoritative state updates to the server----------------------
        # Send this frame's update to the server
        clientData = {"paddle_y": playerPaddleObj.rect.y}
        if playerPaddle == "left":
            clientData.update({
                "ball_x": ball.rect.x,
                "ball_y": ball.rect.y,
                "lScore": lScore,
                "rScore": rScore,
            })
        try:
            send_msg(client, clientData)
        except OSError:
            pass  # the receiver thread will flag the disconnect
#----------------------------------------------------------------------------------------------

# given in assignment -------------------------------------------------------------------------

        # Drawing center dotted line
        for i in centerLine:
            pygame.draw.rect(screen, WHITE, i)

        # Drawing paddles and walls
        for paddle in [playerPaddleObj, opponentPaddleObj]:
            pygame.draw.rect(screen, WHITE, paddle)

        pygame.draw.rect(screen, WHITE, topWall)
        pygame.draw.rect(screen, WHITE, bottomWall)
        updateScore(lScore, rScore, screen, WHITE, scoreFont)
        pygame.display.update()
        clock.tick(60)


def joinServer(ip: str, port: str, errorLabel: tk.Label, app: tk.Tk) -> None:
# Author: Jonathan Linton, Rafe Krouse
# Purpose: Connects the client to the server socket and initializes game configuration upon successful handshake.
# Pre: ip must be a valid IP string, port must be a valid port string, errorLabel and app must be Tkinter widgets.
# Post: Establishes socket connection, withdraws Tkinter window, and launches playGame().
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # no Nagle delay

    try:
        client.connect((ip, int(port)))
    except Exception as e:
        errorLabel.config(text=f"Connection failed: {e}")
        errorLabel.update()
        return

    errorLabel.config(text="Connected, waiting for the other player...")
    errorLabel.update()

    try:
        initData = recv_msg(client)  # blocks until both players are connected
        screenWidth = initData["screenWidth"]
        screenHeight = initData["screenHeight"]
        playerPaddle = initData["playerPaddle"]
    except Exception as e:
        errorLabel.config(text=f"Failed to receive setup info: {e}")
        errorLabel.update()
        client.close()
        return

    errorLabel.config(text="Starting Game...")
    errorLabel.update()

    app.withdraw()
    playGame(screenWidth, screenHeight, playerPaddle, client)
    app.quit()


def startScreen():
# given in assignment
    app = tk.Tk()
    app.title("Server Info")

    image = tk.PhotoImage(file="./assets/images/logo.png")
    
    titleLabel = tk.Label(image=image)
    titleLabel.grid(column=0, row=0, columnspan=2)

    ipLabel = tk.Label(text="Server IP:")
    ipLabel.grid(column=0, row=1, sticky="W", padx=8)
    
    ipEntry = tk.Entry(app)
    ipEntry.grid(column=1, row=1)

    portLabel = tk.Label(text="Server Port:")
    portLabel.grid(column=0, row=2, sticky="W", padx=8)
    
    portEntry = tk.Entry(app)
    portEntry.grid(column=1, row=2)

    errorLabel = tk.Label(text="")
    errorLabel.grid(column=0, row=4, columnspan=2)

    joinButton = tk.Button(text="Join", command=lambda: joinServer(ipEntry.get(), portEntry.get(), errorLabel, app))
    joinButton.grid(column=0, row=3, columnspan=2)

    app.mainloop()


if __name__ == "__main__":
    startScreen()
#---------------------------------------------------------------------------------------------
