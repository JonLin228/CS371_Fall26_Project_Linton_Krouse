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

Install Instructions
====================

Run the following line to install the required libraries for this project:

`pip3 install -r requirements.txt`

Known Bugs
==========
- The server doesn't work because the logic isn't yet written.
- The client doesn't speak to the server

