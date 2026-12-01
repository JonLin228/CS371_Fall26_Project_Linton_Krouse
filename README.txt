Contact Info
============

Group Members & Email Addresses:

    Jonathan Linton, jgli228@uky.edu
    Rafe Krouse, rgkr224@uky.edu

Versioning
==========

Github Link: https://github.com/JonLin228/CS371_Fall26_Project_Linton_Krouse

General Info
============
A two-player networked Pong game for CS 371 (Fall 2026). One computer runs the server
(pong/pongServer.py) and each player runs the client (pong/pongClient.py), enters the server's
IP address and port, and plays against the other over the network.

Run both programs from inside the pong folder, because the client loads its fonts, sounds and
images from paths relative to that folder.

Setup & Virtual Environment Instructions
=========================================

It is recommended to run the project inside a virtual environment to isolate dependencies:

1. Open your terminal inside the project root folder.
2. Create the virtual environment:
   `python3 -m venv venv`
3. Activate the virtual environment:
   - macOS / Linux: `source venv/bin/activate`
   - Windows: `venv\Scripts\activate`
4. Install the required libraries:
   `pip install -r requirements.txt`

The computer running the server needs these too, not only the players' computers.
(requirements.txt picks pygame-ce on Python 3.13 and newer, where pygame 2.5.2 isn't available.)

How to Run the Code
===================

1. Start the Server:
   Open a terminal on the host machine, activate your virtual environment, and run:
   `cd pong`
   `python pongServer.py`

   Press Ctrl+C to stop it. If the firewall asks, allow Python to accept connections.

2. Find the host machine's IP address:
   Run `ipconfig` (Windows), `ifconfig` (macOS) or `hostname -I` (Linux) and look for the IPv4
   address. If the computers are connected through UK's VPN, use the VPN's address.

3. Start the Clients:
   Open a terminal on each player's machine, activate your virtual environment, and run:
   `cd pong`
   `python pongClient.py`

   Enter the server's IP address and port (12345) into the Tkinter startup window and click Join.
   If the server is on the same machine as the client, the IP address is 127.0.0.1.

   On macOS and Linux, use python3 instead of python if there is no virtual environment.

How to Play
===========

- The first player to join is Player 1 (left paddle), the second is Player 2 (right paddle). The
  game starts as soon as both have joined.
- Any number of players can join. Every two players get a game of their own, so a third player waits
  for a fourth and then those two play each other.
- Move your paddle with the up and down arrow keys. The first player to 5 points wins.
- After a game is won, press the space bar to play again. The next game starts once both players
  have pressed it.
- If your opponent leaves, you wait for the next player to join.

Known Bugs
==========

- On a slow network, the ball stops for a moment when it reaches a paddle. The server is waiting to
  hear where that player's paddle was. Dragging the game window also makes the ball wait there.
- On a slow network, the ball can still go through a paddle that moves onto it at the very last moment,
  just after the server has decided that it was a miss.
- A player who sends nothing for 10 seconds is disconnected. On Windows, holding on to the game
  window's title bar for that long counts too.
- If two players in different games both lose their opponent, they are not moved into one game. Each
  waits for someone new to join, or can close the game window and join again.
