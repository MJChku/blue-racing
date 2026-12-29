"""Play on this network: a second door to the game for people in the same home network.

The game itself listens only on this computer. The host may open this door from the menu; it shuts with the game, or when the host says so.
Who comes in needs the code that the host sees: it works once, for five minutes, and five wrong tries spoil it. After that a random secret in a
cookie stands for the person. They may race, and work in one garage of their own. `Guest` passes on what is on its lists and nothing else:
no files, no keys for agents, no language model, no other garage, and none of the host's own buttons.

The door speaks TLS with a certificate that this computer makes for itself. Browsers warn once, because nobody vouches for it. Against someone who
only listens in the network this is as good as any other; someone who can put a computer in between is found out only by comparing the
fingerprint. Without the openssl program the door falls back to plain HTTP, and the menu says what that means. See README.md, "Who can do what".
"""
import collections
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from arena import ActionRate, Gone
from garage import KEY, OPS
from race_server import Console, FILES
from room_paths import data_path

PORT = 8082
LETTERS = '23456789ABCDEFGHJKMNPQRSTUVWXYZ'       # none that look alike
LENGTH, CODE_LIFE, TRIES = 8, 300., 5
GUESTS, LINES, LINES_EACH = 8, 96, 16              # people; connections in all and from one device
QUIET = 12*3600.                                   # after so long without a word a guest has to pair again
HOME_NETS = [ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16')]
# Tunnels into other networks, and networks between programs on this computer. A guest at home comes over none of them.
NOT_HOME = re.compile(r'(lo|utun|tun|tap|ppp|wg|ipsec|gif|stf|awdl|llw|docker|br-|veth|virbr|vmnet|vnic|bridge\d{3}|tailscale|zt)')
# What a guest may ask for. Whatever is not here does not exist for them, also when the game learns something new.
ENTER = frozenset(('practice', 'host', 'join'))
RACE = ENTER | {'state', 'wheel', 'look', 'history', 'start', 'restart', 'rematch', 'finish', 'crew', 'message', 'pit', 'pause', 'leave'}
GARAGE = frozenset(OPS) | {'hands', 'job', 'order', 'leave', 'state', 'since', 'look', 'inspect', 'plan', 'undo', 'keep', 'drop', 'talk', 'write', 'lastdrive', 'drive', 'tunnel', 'flow', 'learn'}
HEAVY = frozenset(('drive', 'tunnel', 'flow'))     # minutes of simulation: one at a time for each guest
LEARN = {'words': False, 'part': False, 'why': False, 'drive': False, 'beside': False, 'agree': False, 'replay': True, 'again': True, 'try': True}      # and which of its pages simulate
OPEN = {'/pair.js': ('pair.js', 'text/javascript'), '/pair.css': ('pair.css', 'text/css')}


class Closed(ValueError):
    """Not for guests."""
    status = 403


def at_home(address):
    try:
        return any(ipaddress.ip_address(address) in net for net in HOME_NETS)
    except ValueError:
        return False


def addresses():
    """The addresses of this computer in home networks. Public ones and those of tunnels are left out."""
    found = []
    try:
        import fcntl
        ask = 0xc0206921 if sys.platform == 'darwin' else 0x8915              # SIOCGIFADDR
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for _, name in socket.if_nameindex():
                if NOT_HOME.match(name):
                    continue
                try:
                    found.append(socket.inet_ntoa(fcntl.ioctl(s, ask, struct.pack('256s', name.encode()[:15]))[20:24]))
                except OSError:
                    pass                                                       # no address there
    except (ImportError, OSError, AttributeError):
        pass
    return [a for a in dict.fromkeys(found) if at_home(a)]


def local_name():
    """The name under which other devices at home find this Mac, or None."""
    if sys.platform == 'darwin':
        try:
            name = subprocess.run(['/usr/sbin/scutil', '--get', 'LocalHostName'], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            name = ''
    else:
        name = ''                                  # other systems answer to such a name only with extra software
    return name.lower()+'.local' if re.fullmatch(r'[A-Za-z0-9-]{1,63}', name) else None


def certificate(home, names):
    """Key and certificate for these names, kept for a year, so that a browser that was told to go on need not ask each evening. None without openssl."""
    home = Path(home)
    pem, about = home/'door.pem', home/'door.json'
    try:
        old = json.loads(about.read_text())
        if pem.is_file() and old['name'] == names[0] and old['until']-time.time() > 20*86400:
            return pem
    except (OSError, ValueError, KeyError, TypeError):
        pass
    tool = shutil.which('openssl') or ('/usr/bin/openssl' if Path('/usr/bin/openssl').exists() else None)
    if not tool:
        return None
    alt = ','.join(('IP:' if re.fullmatch(r'[\d.]+', n) else 'DNS:')+n for n in names)
    # A file instead of -addext: the openssl of older Macs does not know that option.
    config = ('[req]\ndistinguished_name=who\nx509_extensions=ext\nprompt=no\n[who]\nCN=Slipstream on this network\n'
              f'[ext]\nsubjectAltName={alt}\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n')
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(dir=home) as tmp:           # readable by this user alone
        tmp = Path(tmp)
        (tmp/'c').write_text(config)
        try:
            subprocess.run([tool, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-sha256', '-days', '365', '-config', str(tmp/'c'),
                            '-keyout', str(tmp/'k'), '-out', str(tmp/'o')], check=True, capture_output=True, timeout=60)
            text = (tmp/'k').read_text()+(tmp/'o').read_text()
        except (OSError, subprocess.SubprocessError):
            return None
        fd = os.open(tmp/'p', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(text)
        os.replace(tmp/'p', pem)
        (tmp/'j').write_text(json.dumps(dict(name=names[0], until=time.time()+365*86400)))
        os.replace(tmp/'j', about)
    return pem


def fingerprint(pem):
    der = ssl.PEM_cert_to_DER_cert('-----BEGIN CERTIFICATE-----'+Path(pem).read_text().split('-----BEGIN CERTIFICATE-----')[1])
    h = hashlib.sha256(der).hexdigest().upper()
    return ':'.join(h[i:i+2] for i in range(0, 64, 2))


class Bucket:
    """So many at once, and so many a second."""
    def __init__(self, burst, rate):
        self.burst, self.rate, self.left, self.at = burst, rate, burst, time.monotonic()

    def take(self):
        now = time.monotonic()
        self.left = min(self.burst, self.left+(now-self.at)*self.rate)
        self.at = now
        if self.left < 1:
            return False
        self.left -= 1
        return True


class Person:
    """Someone who came in with a code."""
    def __init__(self, address, device):
        self.id = secrets.token_hex(4)
        self.address, self.device, self.name = address, device, ''
        self.owner = None                          # the one garage of this person, fixed at first use
        self.keys = []                             # their places in races
        self.since = self.seen = time.time()
        self.pace, self.races, self.heavy = Bucket(240, 120), Bucket(6, .2), threading.Lock()


def device(agent):
    """A word for the list of the host. The browser's own text is not shown to anyone."""
    for sign, word in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android'), ('Macintosh', 'Mac'), ('Windows', 'Windows'), ('Linux', 'Linux')):
        if sign in (agent or ''):
            return word
    return 'Browser'


class Network:
    """The door, its code and who has come in. All of it is gone when the game ends; only the certificate stays."""
    def __init__(self, game, *, port=PORT, home=None, find=addresses, name=local_name):
        self.game, self.port, self.find, self.name = game, port, find, name
        self.home = Path(home) if home else data_path(Path(__file__).resolve().parent/'network', 'network')
        self.lock = threading.RLock()
        self.doors, self.hosts, self.shown, self.print = [], frozenset(), [], None
        self.people, self.mine = {}, set()         # hash of the secret -> Person; garages that belong to this computer
        self.code, self.until, self.wrong, self.spoilt = None, 0., 0, False
        self.asking = collections.OrderedDict()    # address -> Bucket
        self.lines = {}                            # open connections -> [address, id of the person]

    # ---------- the host's buttons ----------
    def request(self, d):
        op = d.get('op')
        if op == 'on':
            self.on()
        elif op == 'off':
            self.off()
        elif op == 'code':
            with self.lock:
                if not self.doors:
                    raise ValueError('The game is not open to the network')
                self.new_code()
        elif op == 'out':
            self.out(d.get('id'))
        elif op != 'status':
            raise ValueError('Unknown operation')
        return self.status()

    def status(self):
        with self.lock:
            if not self.doors:
                return dict(on=False)
            moved = set(self.find()) != {d.server_address[0] for d in self.doors}
            left = max(0., self.until-time.monotonic()) if self.code else 0.
            code = self.code if left > 0 else None
            return dict(on=True, secure=self.print is not None, fingerprint=self.print, addresses=self.shown,
                        moved=moved, code=code and code[:4]+'-'+code[4:], link=code and self.shown[0]+'#'+code, left=round(left), spoilt=self.spoilt,
                        guests=[dict(id=p.id, name=p.name, device=p.device, address=p.address, seen=round(time.time()-p.seen)) for p in self.people.values()])

    def on(self):
        with self.lock:
            if self.doors:
                return
            found = self.find()
            if not found:
                raise ValueError('This computer has no address in a home network. Connect it to the Wi-Fi or the router first')
            name = self.name()
            names = ([name] if name else [])+found
            pem = certificate(self.home, names)
            context = None
            if pem:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                context.load_cert_chain(pem)
            doors = []
            try:
                port = self.port
                for a in found:
                    doors.append(Door((a, port), self, context))
                    port = doors[0].server_port
            except OSError as exc:
                for d in doors:
                    d.server_close()
                raise ValueError(f'Port {self.port} is in use by another program' if len(doors) == 0 else 'The network changed. Try again') from exc
            self.doors, self.print = doors, pem and fingerprint(pem)
            self.hosts = frozenset(f'{n}:{port}' for n in names)
            self.shown = [f'http{"s" if context else ""}://{n}:{port}/' for n in names]
            self.new_code()
            for d in doors:
                threading.Thread(target=d.serve_forever, kwargs=dict(poll_interval=.2), name='network', daemon=True).start()

    def off(self):
        with self.lock:
            doors, people = self.doors, list(self.people.values())
            self.doors, self.hosts, self.code, self.shown, self.print = [], frozenset(), None, [], None
            self.people.clear()
            self.asking.clear()
        for d in doors:
            d.shutdown()
            d.server_close()
        for p in people:
            self.leave(p)
        self.hang_up()

    def new_code(self):
        self.code = ''.join(secrets.choice(LETTERS) for _ in range(LENGTH))
        self.until, self.wrong, self.spoilt = time.monotonic()+CODE_LIFE, 0, False

    def out(self, person):
        with self.lock:
            entry = next(((k, p) for k, p in self.people.items() if p.id == person), None)
            if entry:
                del self.people[entry[0]]
        if entry:
            self.hang_up(entry[1].id)
            self.leave(entry[1])

    def leave(self, p):
        """Their cars go out of the races as if they had left themselves."""
        for key in p.keys:
            try:
                self.game.arena.request(dict(op='leave', key=key))
            except ValueError:
                pass
        p.keys = []

    def hang_up(self, person=None):
        with self.lock:
            lines = [s for s, (_, who) in self.lines.items() if person is None or who == person]
        for s in lines:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    # ---------- the way in ----------
    def pair(self, given, address, agent):
        """The secret for a new person. Raises Closed with the reason."""
        if not isinstance(given, str) or len(given) > 40:
            raise Closed('That is not a code')
        given = re.sub(r'[\s-]', '', given).upper()
        with self.lock:
            bucket = self.asking.pop(address, None) or Bucket(3, .5)
            self.asking[address] = bucket
            while len(self.asking) > 256:
                self.asking.popitem(last=False)
            if not bucket.take():
                exc = Closed('Too many tries. Wait a few seconds')
                exc.status = 429
                raise exc
            valid = self.code is not None and time.monotonic() < self.until
            # Compared in full whether there is a code or not, so that the time says nothing.
            same = hmac.compare_digest(given.encode(), (self.code if valid else '-'*LENGTH).encode())
            if not valid:
                raise Closed('This code has run out. Ask for a new one on the computer that runs the game')
            if not same:
                self.wrong += 1
                if self.wrong >= TRIES:
                    self.code, self.spoilt = None, True
                raise Closed('That is not the code')
            self.tidy()
            if len(self.people) >= GUESTS:
                raise Closed('The game is full')
            self.code = None
            secret = secrets.token_urlsafe(32)
            self.people[hashlib.sha256(secret.encode()).digest()] = Person(address, device(agent))
            return secret

    def tidy(self):
        for k in [k for k, p in self.people.items() if time.time()-p.seen > QUIET]:
            p = self.people.pop(k)
            threading.Thread(target=self.leave, args=(p,), daemon=True).start()

    def person(self, secret):
        with self.lock:
            p = self.people.get(hashlib.sha256(secret.encode()).digest()) if secret else None
            if p:
                p.seen = time.time()
            return p

    # ---------- what a guest may do ----------
    def own(self, p, owner):
        """A guest works in one garage. It cannot be one that this computer uses, nor that of another guest."""
        if not isinstance(owner, str) or owner.startswith(KEY) or len(owner) != 40 or not owner.isalnum():
            raise Closed('Invalid profile')
        with self.lock:
            if p.owner is None:
                if owner in self.mine or any(q.owner == owner for q in self.people.values()):
                    raise Closed('This garage belongs to somebody else')
                p.owner = owner
            if p.owner != owner:
                raise Closed('This garage belongs to somebody else')

    def race(self, p, d):
        op = d.get('op')
        if op not in RACE:
            raise Closed('Not for guests')
        arena = self.game.arena
        if op not in ENTER:
            with self.lock:
                if d.get('key') not in p.keys:
                    raise Gone('Session unavailable')
            out = arena.request(d, encoded=True, hosted=True)
            if op == 'leave':
                with self.lock:
                    p.keys = [k for k in p.keys if k != d['key']]
            return out
        if d.get('external'):
            raise Closed('Agents of your own can drive only on the computer that runs the game')
        if d.get('person') is not True:
            raise Closed('The language model of the host is not shared. Choose You drive')
        self.own(p, d.get('owner'))
        if not p.races.take():
            raise ActionRate('Too many races in a row. Wait a few seconds')
        out = arena.request(d, encoded=True, hosted=True)
        with self.lock:
            p.name = out['car']['name']
            p.keys.append(out['manager'])
            old, p.keys = p.keys[:-2], p.keys[-2:]     # the page enters the next race before it leaves the last
            gone = not any(q is p for q in self.people.values())
        for key in p.keys if gone else old:            # thrown out in the meantime
            try:
                arena.request(dict(op='leave', key=key))
            except ValueError:
                pass
        if gone:
            raise Closed('Not connected any more')
        return out

    def workshop(self, p, d, work):
        op = d.get('op')
        if 'ops' in d:
            if not isinstance(d['ops'], list) or not all(isinstance(x, dict) and x.get('op') in OPS for x in d['ops']):
                raise Closed('Not for guests')
        if op not in GARAGE and not (op is None and 'ops' in d):
            raise Closed('Agents can work only on the computer that runs the game' if op in ('grant', 'revoke') else 'Not for guests')
        if op == 'hands' and ('steps' in d or 'go_on' in d):                    # lists of steps are for agents
            raise Closed('Agents can work only on the computer that runs the game')
        what = d.get('what') if op == 'learn' else None
        if op == 'learn' and not (isinstance(what, str) and what in LEARN):
            raise Closed('Not for guests')
        self.own(p, d.get('owner'))
        if op not in HEAVY and not LEARN.get(what):
            return work(d)
        if not p.heavy.acquire(blocking=False):
            raise ActionRate('One test at a time. The last one is still running')
        try:
            return work(d)
        finally:
            p.heavy.release()

    def rooms(self):
        """Races that wait for more people, so that nobody has to read out a second code."""
        arena = self.game.arena
        with arena.lock:
            return [dict(code=r.code, host=r.cars[0].name) for r in list(arena.rooms.values()) if not r.solo and r.run == 'waiting' and r.cars]


class Door(ThreadingHTTPServer):
    """One listener on one address of this computer. It has the game, and no more of the server than guests need."""
    allow_reuse_address = True

    def __init__(self, address, network, context):
        self.network, self.context = network, context
        self.garage, self.arena, self.release = network.game.garage, network.game.arena, network.game.release
        self.here = ipaddress.ip_address(address[0])
        super().__init__(address, Guest)

    def verify_request(self, request, address):
        n = self.network
        if not at_home(address[0]) and not (self.here.is_loopback and ipaddress.ip_address(address[0]).is_loopback):
            return False
        with n.lock:
            if len(n.lines) >= LINES or sum(a == address[0] for a, _ in n.lines.values()) >= LINES_EACH:
                return False
            n.lines[request] = [address[0], None]
        return True

    def finish_request(self, request, address):
        """In the thread of this connection: a slow handshake holds up nobody else."""
        n, line = self.network, request
        try:
            if self.context:
                request.settimeout(6)
                if request.recv(1, socket.MSG_PEEK) != b'\x16':
                    return self.point_to_tls(request)
                line = self.context.wrap_socket(request, server_side=True)
                with n.lock:
                    n.lines[line] = n.lines.pop(request)
            Guest(line, address, self)
        except (OSError, ValueError):
            pass                                   # gone, or not a browser
        finally:
            with n.lock:
                n.lines.pop(line, None)
                n.lines.pop(request, None)
            if line is not request:
                try:
                    line.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                line.close()

    def point_to_tls(self, request):
        """Somebody typed the address without https."""
        head = request.recv(4096).decode('latin-1')
        host = next((x.split(':', 1)[1].strip().lower() for x in head.split('\r\n')[1:] if x.lower().startswith('host:')), '')
        if head.startswith('GET ') and host in self.network.hosts:
            request.sendall(f'HTTP/1.1 301 Moved\r\nLocation: https://{host}/\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())

    def handle_error(self, request, address):
        import traceback
        traceback.print_exc()


class Guest(Console):
    """The console for people in the network. Every way in is on a list, and nothing is answered before the checks."""
    protocol_version = 'HTTP/1.1'                  # one connection for many messages: a handshake for each turn of the wheel would be slow
    disable_nagle_algorithm = True
    wbufsize = -1
    person = None

    def version_string(self):
        return 'Slipstream'

    def log_message(self, *args):
        pass                                       # neither addresses nor codes in the terminal

    def end_headers(self):
        for k, v in (('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'DENY'), ('Cross-Origin-Resource-Policy', 'same-origin')):
            self.send_header(k, v)
        if self.close_connection:
            self.send_header('Connection', 'close')
        super().end_headers()

    def local(self):
        return True                                # `front` has looked at everything

    def error(self, status, message):
        self.close_connection = True               # there may be an unread rest
        super().error(status, 'The computer that runs the game cannot store or do this now' if status == 503 else message)

    def front(self, writes):
        """Who is it, and did their own page send this? A name that was not shown means that another site points here (DNS rebinding)."""
        n = self.server.network
        host, origin = self.headers.get_all('Host') or [], self.headers.get('Origin')
        site = f'http{"s" if self.server.context else ""}://{host[0].lower()}' if len(host) == 1 else None
        good = site is not None and host[0].lower() in n.hosts and (origin == site or origin is None and not writes)
        if not good or self.headers.get('Transfer-Encoding') or self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none') and (
                writes or self.headers.get('Sec-Fetch-Mode') != 'navigate'):
            self.error(403, 'Open the address that the game shows')
            return False
        secret = next((v for k, _, v in (c.strip().partition('=') for c in (self.headers.get('Cookie') or '').split(';')) if k == 'slipstream'), '')
        self.person = n.person(secret)
        if self.person:
            with n.lock:
                if self.connection in n.lines:
                    n.lines[self.connection][1] = self.person.id
            if not self.person.pace.take():
                self.error(429, 'Too many requests')
                return False
        return True

    def small(self, body, mime, **headers):
        self.send_response(200)
        for k, v in dict({'Content-Type': mime, 'Content-Length': str(len(body)), 'Cache-Control': 'no-store',
                          'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"}, **headers).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.front(False):
            return
        path = urlsplit(self.path).path
        web = Path(__file__).resolve().parent/'race'
        if path in OPEN:
            name, mime = OPEN[path]
            return self.small((web/name).read_bytes(), mime+'; charset=utf-8')
        if not self.person:
            if path in ('/', '/race'):
                return self.small((web/'pair.html').read_bytes(), 'text/html; charset=utf-8')
            return self.error(401, 'Not connected. Enter the code first')
        if path == '/rooms':
            return self.reply(200, dict(rooms=self.server.network.rooms()))
        prefix = f'/build/{self.server.release}/'
        if path not in ('/circuit', '/parts') and ('/'+path[len(prefix):] if path.startswith(prefix) else path) not in FILES:
            return self.error(404, 'Unknown endpoint')
        super().do_GET()

    def page(self, body):
        return body.replace(b'<body class="menu">', b'<body class="menu guest">', 1)

    def do_POST(self):
        if not self.front(True):
            return
        if self.path == '/pair':
            return self.pair()
        if not self.person:
            return self.error(401, 'Not connected. Enter the code first')
        if self.path not in ('/arena', '/garage'):
            return self.error(404, 'Unknown endpoint')
        super().do_POST()

    def pair(self):
        n = self.server.network
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 200:
                raise ValueError
            d = json.loads(self.rfile.read(length))
            secret = n.pair(d['code'], self.client_address[0], self.headers.get('User-Agent'))
        except Closed as exc:
            return self.error(exc.status, str(exc))
        except (KeyError, ValueError, TypeError, RecursionError):
            return self.error(400, 'That is not a code')
        self.small(b'{}', 'application/json', **{'Set-Cookie': f'slipstream={secret}; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if self.server.context else '')})

    def race(self, data):
        return self.server.network.race(self.person, data)

    def at_home(self, data):
        pass

    def workshop(self, data):
        return self.server.network.workshop(self.person, data, super().workshop)
