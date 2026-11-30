"""Haunted House client (Member 6). Run: python client.py --name Alex"""
import argparse
import queue
import socket
import threading

from network.protocol import ConnectionClosed, LineReader, send


def receiver(sock, asks):
    """Background thread: prints everything the server sends, even mid-typing."""
    reader = LineReader(sock)
    try:
        while True:
            msg = reader.read()
            kind = msg.get("type")
            if kind == "say":
                print(msg.get("text", ""), flush=True)
            elif kind == "event":
                print(f"\n[LIVE] {msg.get('text', '')}", flush=True)
            elif kind == "ask":
                asks.put(msg.get("prompt", "> "))
    except ConnectionClosed:
        pass
    finally:
        asks.put(None)  # tells the main loop the server is gone


def main():
    p = argparse.ArgumentParser(description="Haunted House client")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5050)
    p.add_argument("--name")
    args = p.parse_args()
    name = args.name or input("Your name: ").strip() or "Player"
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((args.host, args.port))
    except OSError:
        print(f"Could not connect to {args.host}:{args.port} - is the server running?")
        return
    send(sock, {"type": "hello", "name": name})
    asks = queue.Queue()
    threading.Thread(target=receiver, args=(sock, asks), daemon=True).start()
    try:
        while True:
            prompt = asks.get()
            if prompt is None:
                break
            try:
                answer = input(prompt)
            except EOFError:
                break
            send(sock, {"type": "answer", "text": answer})
    except (ConnectionClosed, KeyboardInterrupt):
        pass
    finally:
        sock.close()
        print("\nDisconnected.")


if __name__ == "__main__":
    main()