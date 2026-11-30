""" Haunted House sever.  One thread per client. Run: python server.port"""

import argparse
import os 
import socket
import threading

from core.game import DIFFICULTY, Game, build_settings
from network.gameio import Context, SocketIO
from network.hub import hub
from core.Player import Player
from network.protocol import ConnectionClosed 
from core.Scoreboard import ScoreBoard

BASE = os.path.dirname(os.path.abspath(__file__))

def lob(text):
    print(text, flush =True)

def handle_client(conn,hub,args):
    """ Runs in is own thread"""
    
    io = SocketIO(conn)
    name = None
    try:
        hello = io.reader.read()
        wanted = str(hello.get("name") or "Player")[:16]
        name = hub.register(wanted,io)
        log(f"[+] {name} connected")
        io.say(f" Welcome to the huanted House,{name}! Escape through five rooms")
        hub.brodcast("join",f"{name} joined the house", exclude = name)
        setting = build_settings(args.difficulty, args.riddles, args.inventory_size)
        player = Player(name, setting["health"])
        game = Game.run(setting,player,hub.scoreboard,None)
        result = game.run(Context(io, hub, name), allow_save=False)
        io.say(f"\nGame finished ({result}). Thanks for playing!")
    except ConnectionClosed:
        log(f"[!]{name or 'a client'} disconnected mid-game")
    finally:
        if name: 
            hub.unregister(name)
            hub.brodcast("leave",f"{name} left the house")
            log(f"[-]{name} left")
        conn.close()

def serve(host,port, hub, args,stop_event= None):
    srv =socket.socket(socket.AF_INET, socket.SOCK_STREAM )
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen()
    srv.settimeout(0.5)
    log(f"Haunted House server listening on {host}:{port}")
    try:
        while not(stop_event and stop_event.is_set()):
            try:
                conn,addr = srv.accept()
            except socket.timeout:
                continue
            threading.Thread(target= handle_client, args=(conn,hub,args), daemon = True).start()
    except KeyboardInterrupt :
        log("shutting down.")

def main():
    p = argparse.ArgumentParser(description="Haunted House multiplayer server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5050)
    p.add_argument("--difficulty", choices=DIFFICULTY, default="normal")
    p.add_argument("--scores-file", default=os.path.join(BASE, "data", "scores.json"))
    p.add_argument("--riddles", default=os.path.join(BASE, "data", "riddles.json"))
    p.add_argument("--inventory-size", type=int, default=5)
    p.add_argument("--coins", type=int, default=3, help="coins shared by all players")
    p.add_argument("--ghost-interval", type=float, default=8.0,
                   help="seconds between ghost attacks")
    args = p.parse_args()
    hub = Hub(ScoreBoard(args.scores_file), args.coins, args.ghost_interval)
    hub.start()
    try:
        serve(args.host, args.port, hub, args)
    finally:
        hub.stop()


if __name__ == "__main__":
    main()

        