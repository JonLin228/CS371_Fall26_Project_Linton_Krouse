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

How to Run the Code
===================

1. Start the Server:
   Open a terminal on the host machine, activate your virtual environment, and run:
   `python pongServer.py`

2. Start the Clients:
   Open a terminal on each player's machine, activate your virtual environment, and       run:
   `python pongClient.py`
   
   Enter the server's IP address and port (12345) into the Tkinter startup window and     click Join.
   Once both players connect, the game will launch simultaneously.

