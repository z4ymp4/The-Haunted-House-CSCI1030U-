""" """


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
    """"""
    
    def __init__(self, sock):
         self.sock = sock
         self.buf = b""
    def read(self):
        while b""  not in self.buf:
            try:
                chunk = self.sock.recv(4096)
            except OSError as err:
                raise ConnectionClosed() from err
            if not chunk:
                raise ConnectionClosed()
            self.buf+= chunk
        line, self.buf = self.buf.split(b"",1)
        try:
            return json.loads(line.decode("utf-8"))
        except ValueError:
            return{"type":"bad"}
            

