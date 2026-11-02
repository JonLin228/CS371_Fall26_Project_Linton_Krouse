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

# Use this file to write your server logic
# You will need to support at least two clients
# You will need to keep track of where on the screen (x,y coordinates) each paddle is, the score 
# for each player and where the ball is, and relay that to each client
# I suggest you use the sync variable in pongClient.py to determine how out of sync your two
# clients are and take actions to resync the games