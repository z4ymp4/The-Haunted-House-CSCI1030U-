import json

class ConnectionClosed(Exception):
    """ """

def send(sock, msg, lock = None):
    data = (json.dumps(msg)+"\n").encode("utf-8")
    try:
        if lock is not None:
            with lock:
                sock.sendall(data)
        else:
                sock.sendall(data)
    except OSError as err:
        raise ConnectionClosed() from err

class LineReader:
    pass

