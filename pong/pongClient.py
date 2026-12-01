# =================================================================================================
# Contributing Authors:	    Jonathan Linton, Rafe Krouse
# Email Addresses:          jgli228@uky.edu, rgkr224@uky.edu
# Date:                     2026-11-30
# Purpose:                  The Pong client. Connects to the server, runs the game window, sends
#                           this player's paddle position and draws the game state it receives.
# Misc:                     Every message is one line of text, described at the top of pongServer.py. A
#                           background thread reads the socket so the game loop never blocks and
#                           never falls behind.
#
#                           The server moves the ball and keeps the score. This file only moves our
#                           own paddle and draws what the server says.
# =================================================================================================

import pygame # draws the game, plays the sounds and reads the keys
import tkinter as tk # the window that asks for the server's IP and port
import sys # used to close the program
import socket # the connection to the server
import threading # added because we use threads
from typing import TextIO # added for the type hint of what we read lines from

from assets.code.helperCode import *

TIMEOUT = 10    # Give up on the server if it is silent for this many seconds


# Added: Messages and background networking thread---------------------------------------------
def send_line(sock: socket.socket, values: list) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Sends a list of values as one line of text, with spaces between the values
    # Pre: sock must be connected, and none of the values can have a space or a newline in it
    # Post: The line was sent, for example [215, 0, 482] as "215 0 482" and a newline
    line = " ".join(str(value) for value in values) + "\n"
    sock.sendall(line.encode())


def receiverThread(reader: TextIO, shared: dict, lock: threading.Lock) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Continuously reads incoming server messages in a background thread and keeps only the newest
    # Pre: reader must read from a connected socket, shared must be a shared dictionary, lock must be a threading Lock
    # Post: Continuously updates the shared dictionary with the newest game state or sets the disconnected flag
    try:
        # Read one line at a time. This thread can wait here without freezing the game window. The loop
        # ends by itself when the server disconnects.
        for line in reader:
            # If the connection was lost in the middle of a line, the rest of it is missing
            if not line.endswith("\n"):
                break

            # "1 483 215" -> [1, 483, 215], then replace the old state with the new one
            state = [int(value) for value in line.split()]
            with lock:
                shared["state"] = state
    except (OSError, ValueError):
        pass    # The connection was lost, or the message wasn't made of numbers

    # Let the game loop know that the connection is gone, and end this thread
    with lock:
        shared["disconnected"] = True
# ---------------------------------------------------------------------------------------------

# given in assignment--------------------------------------------------------------------------
def playGame(screenWidth: int, screenHeight: int, playerPaddle: str, client: socket.socket, reader: TextIO) -> None:
    # Author: Given in assignment, parts marked "Added" and "Changed" by Jonathan Linton, Rafe Krouse
    # Purpose: Runs the game window until the player closes it
    # Pre: client must be connected to the server, reader must read from client, playerPaddle must be "left"
    #      or "right"
    # Post: The game window is closed and the program exits

    # Pygame inits
    pygame.mixer.pre_init(44100, -16, 2, 2048)
    pygame.init()

    # Constants
    WHITE = (255, 255, 255)
    clock = pygame.time.Clock()
    scoreFont = pygame.font.Font("./assets/fonts/pong-score.ttf", 32)
    winFont = pygame.font.Font("./assets/fonts/visitor.ttf", 48)
    smallFont = pygame.font.Font("./assets/fonts/visitor.ttf", 24)  # Added: for the Play Again text
    pointSound = pygame.mixer.Sound("./assets/sounds/point.wav")
    bounceSound = pygame.mixer.Sound("./assets/sounds/bounce.wav")

    # Display objects
    screen = pygame.display.set_mode((screenWidth, screenHeight))
    #winmessage got moved because we ran into connection problems where the score would stop updating
    topWall = pygame.Rect(-10, 0, screenWidth + 20, 10)
    bottomWall = pygame.Rect(-10, screenHeight - 10, screenWidth + 20, 10)
    # The dotted line is made of many small squares
    centerLine = []
    for i in range(0, screenHeight, 10):
        centerLine.append(pygame.Rect((screenWidth / 2) - 5, i, 5, 5))

    # Paddle properties and init
    paddleHeight = 50
    paddleWidth = 10
    paddleStartPosY = (screenHeight / 2) - (paddleHeight / 2)
    leftPaddle = Paddle(pygame.Rect(10, paddleStartPosY, paddleWidth, paddleHeight))
    rightPaddle = Paddle(pygame.Rect(screenWidth - 20, paddleStartPosY, paddleWidth, paddleHeight))

    # Only used for drawing, the server is the one that moves the ball
    ball = Ball(pygame.Rect(screenWidth / 2, screenHeight / 2, 5, 5), -5, 0)

    # Changed: The window's title also shows which player we are
    if playerPaddle == "left":
        opponentPaddleObj = rightPaddle
        playerPaddleObj = leftPaddle
        pygame.display.set_caption("Pong - Player 1 (left paddle)")
    else:
        opponentPaddleObj = leftPaddle
        playerPaddleObj = rightPaddle
        pygame.display.set_caption("Pong - Player 2 (right paddle)")

    # What the server last told us
    lScore = 0
    rScore = 0
    bounces = 0         # Added: how many times the ball has bounced, to know when to play the sound
    gameOver = False    # Added: True while someone has won
    again = False       # Added: True once we have asked to play again

    # sync was giving connection and lag issues when both clients moved their own ball
    # instead the server moves the only ball, and we tell it the sync number of the state we are showing
    # we also used a background "daemon receiver thread" called receiverThread
    # which reads one line of text for every message
    # this gave the game a dedicated background thread that continuously reads the socket
    # without letting network latency freeze or lag the main Pygame render loop
#---------------------------------------------------------------------------------------------

# Added: Initialize and start background receiver daemon thread-------------------------------
    # shared is how the receiver thread hands the game state to this loop. Until the first one arrives,
    # it holds what the game looks like at the start, in the order shown at the top of pongServer.py.
    # A daemon thread doesn't keep the program running once the game window is closed.
    shared = {"state": [0, 0, 215, 215, 320, 240, 0, 0, 0], "disconnected": False}
    lock = threading.Lock()
    threading.Thread(target=receiverThread, args=(reader, shared, lock), daemon=True).start()
#---------------------------------------------------------------------------------------------

# given in assignment ------------------------------------------------------------------------
    while True:
        # Wiping the screen
        screen.fill((0, 0, 0))

        # Getting keypress events
        for event in pygame.event.get():
            # The player closed the window. The server notices that we have disconnected.
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            # A key was pressed, so start moving (the paddle keeps moving until the key is let go)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_DOWN:
                    playerPaddleObj.moving = "down"
                elif event.key == pygame.K_UP:
                    playerPaddleObj.moving = "up"
                # Added: Once someone has won, the space bar asks for another game
                elif event.key == pygame.K_SPACE and gameOver:
                    again = True

            # Changed: Only stop if the released key is for the direction we are moving in. Otherwise,
            # switching quickly from one arrow key to the other would stop the paddle.
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_DOWN and playerPaddleObj.moving == "down":
                    playerPaddleObj.moving = ""
                elif event.key == pygame.K_UP and playerPaddleObj.moving == "up":
                    playerPaddleObj.moving = ""

        # Move only the local player's paddle (the opponent's comes from the server). We do this here,
        # without waiting for the server, so that our paddle reacts to the keys right away. The checks
        # keep it from going into the walls, which are 10 pixels thick.
        if playerPaddleObj.moving == "down":
            if playerPaddleObj.rect.bottomleft[1] < screenHeight - 10:
                playerPaddleObj.rect.y += playerPaddleObj.speed
        elif playerPaddleObj.moving == "up":
            if playerPaddleObj.rect.topleft[1] > 10:
                playerPaddleObj.rect.y -= playerPaddleObj.speed
#---------------------------------------------------------------------------------------------

# Added: Fetch the latest shared state from the background thread safely-----------------------
        # Get the latest server state
        with lock:
            state = shared["state"]
            disconnected = shared["disconnected"]

        # Split it into its parts. ready is whether both players are here. The clients do not run
        # physics, so the ball goes exactly where the server says it is.
        ready, sync, leftY, rightY, ball.rect.x, ball.rect.y, newL, newR, newBounces = state

        # Put the opponent's paddle where the server says it is
        if playerPaddle == "left":
            opponentPaddleObj.rect.y = rightY
        else:
            opponentPaddleObj.rect.y = leftY

        # Play the sounds if the numbers went up (they go down to 0 when a new game starts)
        if newL + newR > lScore + rScore:
            pointSound.play()
        if newBounces > bounces:
            bounceSound.play()
        lScore, rScore, bounces = newL, newR, newBounces

        # Someone has won if they have 5 points. Once a new game has started, forget that we asked to play again
        gameOver = ready and (lScore > 4 or rScore > 4)
        if not gameOver:
            again = False

        # Choose the text for the middle of the screen. If there isn't any, the game is being played.
        if disconnected:
            message = "Connection lost"
        elif not ready:
            message = "Waiting for opponent"
        elif lScore > 4:
            message = "Player 1 Wins!"
        elif rScore > 4:
            message = "Player 2 Wins!"
        else:
            message = ""
#----------------------------------------------------------------------------------------------

# given in assignment -------------------------------------------------------------------------

        # Changed: Show the message if there is one, instead of only when someone wins
        if message != "":
            textSurface = winFont.render(message, False, WHITE, (0, 0, 0))
            textRect = textSurface.get_rect()
            textRect.center = (screenWidth // 2, screenHeight // 2)

            # Added: Below the win message, show how to play again (or that we are waiting for the
            # opponent to want to). The text is empty for the other messages.
            smallText = ""
            if gameOver and not disconnected:
                smallText = "Waiting for opponent" if again else "Press SPACE to play again"
            smallSurface = smallFont.render(smallText, False, WHITE, (0, 0, 0))
            smallRect = smallSurface.get_rect()
            smallRect.center = (screenWidth // 2, screenHeight // 2 + 50)
        # With no message the game is being played, so draw the ball
        else:
            pygame.draw.rect(screen, WHITE, ball)
#----------------------------------------------------------------------------------------------

# Added: Send local paddle position to the server---------------------------------------------
        # Send this frame's update to the server. The sync number tells it which state was on our screen
        # when our paddle was here, so that it can judge fairly whether we hit the ball.
        try:
            send_line(client, [playerPaddleObj.rect.y, int(again), sync])
        except OSError:
            pass  # the receiver thread will flag the disconnect
#----------------------------------------------------------------------------------------------

# given in assignment -------------------------------------------------------------------------

        # Drawing center dotted line
        for i in centerLine:
            pygame.draw.rect(screen, WHITE, i)

        # Changed: The message is drawn after the dotted line, so that the line doesn't cover it
        if message != "":
            screen.blit(textSurface, textRect)
            screen.blit(smallSurface, smallRect)

        # Drawing paddles and walls
        for paddle in [playerPaddleObj, opponentPaddleObj]:
            pygame.draw.rect(screen, WHITE, paddle)

        pygame.draw.rect(screen, WHITE, topWall)
        pygame.draw.rect(screen, WHITE, bottomWall)
        updateScore(lScore, rScore, screen, WHITE, scoreFont)

        # Show everything we just drew
        pygame.display.update()

        # Changed: tick_busy_loop is a more exact version of tick. On some computers tick waits too
        # long, and the game runs at about half speed.
        clock.tick_busy_loop(60)
#----------------------------------------------------------------------------------------------


def joinServer(ip: str, port: str, errorLabel: tk.Label, app: tk.Tk) -> None:
    # Author: Jonathan Linton, Rafe Krouse
    # Purpose: Connects the client to the server socket and initializes game configuration upon successful handshake.
    # Pre: ip must be a valid IP string, port must be a valid port string, errorLabel and app must be Tkinter widgets.
    # Post: Establishes socket connection, withdraws Tkinter window, and launches playGame(). If that fails,
    #       errorLabel says why and the window stays open.

    # update_idletasks redraws the window without handling clicks. (The update method would also handle
    # a second click on Join, which would join the game twice.)
    errorLabel.config(text="Connecting...")
    errorLabel.update_idletasks()

    # Create a TCP socket (SOCK_STREAM). TCP makes sure that messages arrive, and in the right order.
    # Connecting, sending and receiving raise an error if nothing happens for TIMEOUT seconds.
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.settimeout(TIMEOUT)
    client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # no Nagle delay

    # Connect, and wait for the setup info. Anything that goes wrong (no server there, a port that isn't
    # a number) ends up in the except, which shows the reason and lets the player try again.
    try:
        client.connect((ip.strip(), int(port)))

        # makefile lets us read the socket one line at a time, like a text file. The first line is the
        # server's setup info, for example "left 640 480".
        reader = client.makefile("r")
        playerPaddle, screenWidth, screenHeight = reader.readline().split()
    except Exception as e:
        errorLabel.config(text=f"Connection failed: {e}")
        client.close()
        return

    # Hide this window, and play until the game window is closed
    app.withdraw()
    playGame(int(screenWidth), int(screenHeight), playerPaddle, client, reader)
    app.quit()


def startScreen() -> None:
    # Author: Given in assignment, annotated by Jonathan Linton, Rafe Krouse
    # Purpose: Shows the window that asks for the server's IP address and port
    # Pre: The program must be run from inside the pong folder, so that the logo can be found
    # Post: The player joined a game or closed the window

    # The window itself
    app = tk.Tk()
    app.title("Server Info")

    # The logo at the top
    image = tk.PhotoImage(file="./assets/images/logo.png")

    titleLabel = tk.Label(image=image)
    titleLabel.grid(column=0, row=0, columnspan=2)

    # The box for the IP address
    ipLabel = tk.Label(text="Server IP:")
    ipLabel.grid(column=0, row=1, sticky="W", padx=8)

    ipEntry = tk.Entry(app)
    ipEntry.grid(column=1, row=1)

    # The box for the port
    portLabel = tk.Label(text="Server Port:")
    portLabel.grid(column=0, row=2, sticky="W", padx=8)

    portEntry = tk.Entry(app)
    portEntry.grid(column=1, row=2)

    # Empty until joinServer has something to tell the player
    errorLabel = tk.Label(text="")
    errorLabel.grid(column=0, row=4, columnspan=2)

    # Clicking Join calls joinServer with whatever is in the two boxes at that moment
    joinButton = tk.Button(text="Join", command=lambda: joinServer(ipEntry.get(), portEntry.get(), errorLabel, app))
    joinButton.grid(column=0, row=3, columnspan=2)

    # Show the window, and handle clicks and typing until it is closed
    app.mainloop()


# Show the start screen, but only if this file was run directly
if __name__ == "__main__":
    startScreen()
