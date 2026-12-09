#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from threading import Thread
import socket, time, os, base64, re, datetime
from urllib.parse import urlparse
class Needle(Thread):
    def __init__(self, client, addr, parent):
        Thread.__init__(self)
        self.daemon = True
        self.client = client
        self.parent = parent

    def run(self):
        data = self.client.recv(1024).decode('utf-8', errors='ignore')
        if data:
            if data.startswith("HEAD"):
                self.parent.data_arrived(data)
                current_date = datetime.datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S GMT")
                self.client.send(("""HTTP/1.1 200 OK
Server: UFONet Galactic Cyber Warfare
Date: """ + current_date + """
Content-Type: text/html
Content-Length: """+str(len('thanks for coming!'))+"""
Connection: close

""").encode('utf-8'))
                self.client.close()
            else:
                self.parent.data_arrived(data)
                self.client.send('Welcome to UFONet mothership! ;-)\n'.encode('utf-8'))
                self.client.send(('='*40).encode('utf-8'))
                self.client.send("\n\nStream:\n".encode('utf-8'))
                self.client.send(('-'*15 + "\n\n").encode('utf-8'))
                try:
                    f = open("mothership", 'r') # read mothership stream
                    self.client.send(str(f.read()).encode('utf-8'))
                    f.close()
                except FileNotFoundError:
                    self.client.send(b"Mothership stream not found.")
                self.client.close()
        self.parent.client_finished(self)

class Doll(Thread):
    def __init__(self, parent):
        Thread.__init__(self)
        self.daemon = True
        self._clients = []
        self._armed = True
        self.ready = False
        self.running =False
        self.parent = parent
        self.real_zombies = [] # 100% vulnerable zombies
        if os.path.exists('mothership') == True:
            os.remove('mothership') # remove mothership stream 
        with open('alien') as f: # call alien to verify vulnerability
            self.alien = f.read().splitlines()
        f.close()

    def data_arrived(self, data):
        self.check_zombie(data)
        try:
            if os.path.exists("mothership") and os.path.getsize("mothership") > 10485760:
                return
        except Exception:
            pass
        f = open("mothership", 'a') # append data mothership stream
        f.write(data[:65536])
        f.close()

    def check_zombie(self, data): # check for requests received by a zombie
        if str(''.join(self.alien)) in data: # hash check
            if "%7C" in data: # %7C -> |
                regex_zmb = re.compile('{}(.*){}'.format(re.escape('%7C'), re.escape(' HTTP'))) # regex magics
            else:
                regex_zmb = re.compile('{}(.*){}'.format(re.escape('|'), re.escape(' HTTP'))) # regex magics
            pattern_zmb = re.compile(regex_zmb)
            zombie_vul = re.findall(pattern_zmb, data)
            if zombie_vul not in self.real_zombies: # add zombies only one time
                self.real_zombies.append(zombie_vul)

    def client_finished(self, _thread):
        self._clients.remove(_thread)

    def shutdown(self):
        if self.ready:
            self.socket.shutdown(socket.SHUT_RDWR)
            self.socket.close()
        self.running = False
        self._armed = False
        self.ready = False

    def run(self):
        while not self.running and self._armed:
            try:
                s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
                s.bind(('', 8080))
                self.running = True
            except socket.error as e:
                print("\n[Warning] Doll socket busy, retry opening")
                if e.errno == 98: # if is in use wait a bit and retry
                    time.sleep(3)
                else:
                    return
        if not self._armed:
            print("\n[Error] Doll not armed")
            return
        self.socket = s
        self.ready = True
        s.listen(1)
        while self.running and self._armed:
            try:
                conn, addr = s.accept()
            except socket.timeout:
                print("\n[Warning] Socket is giving timeout...")
                pass
            except socket.error as e:
                if self.ready == False:
                    return
                else:
                    break
            else:
                t = Needle(conn, addr, self)
                t.start()
                self._clients.append(t)
        if self.ready:
            s.close()
            self.ready = False
