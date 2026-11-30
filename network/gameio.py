""""""
import threading

from network.protocol import LineReader,send 


class LocalIO:
   """ """
   def say(self,text):
       print(text)
       
       
   def ask(self,prompt):
        return input(prompt)

class SocketIO:
    """"""
    def __int__(self,sock):
        self.sock =sock
        self.reader = LineReader(sock)
        self.send_lock = threading.Lock()
    
    def send(self,msg):
        send(self.sock,msg,self.send_lock)
    
    def say(self,text):
        self.send({"type": "say", "text": text})
    def ask(self, prompt):
       self.send({"type": "ask", "prompt": prompt})
       while True:
          msg = self.reader.read()
          if msg.get("type") == "answer":
              return str(msg.get("text", ""))
class Context:
    """What a room sees: say/ask/event plus the shared hub."""

    def __init__(self, io, hub, name):
        self.io = io
        self.hub = hub
        self.name = name

    def say(self, text):
        self.io.say(text)

    def ask(self, prompt):
        while True:
            answer = self.io.ask(prompt)
            command = answer.strip().lower()
            if command == "/scores":
                self.io.say(self.hub.scoreboard.text())
            elif command == "/who":
                self.io.say(self.hub.who_text())
            else:
                return answer

    def event(self, kind, text):
        """Tell every OTHER player something happened."""
        self.hub.broadcast(kind, text, exclude=self.name)
