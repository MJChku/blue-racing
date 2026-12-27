"""Standard-library client for an external room driver. See README.md, Bring an agent."""
import argparse
import base64
import binascii
from getpass import getpass
import ipaddress
import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ARENA = "http://127.0.0.1:8081/arena"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_local_opener = build_opener(ProxyHandler({}), _NoRedirect())


def local_url(url):
    """Keep the room key and model telemetry on this computer, including on retry."""
    parts = urlsplit(url)
    host = parts.hostname
    if host == 'localhost':
        host = '127.0.0.1'
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        raise ValueError('Use a loopback address such as http://127.0.0.1:8081') from None
    if not address.is_loopback or parts.scheme not in ('http','https') or parts.username is not None or parts.fragment:
        raise ValueError('Expected an HTTP loopback URL without credentials or fragment')
    authority = f'[{address}]' if address.version == 6 else str(address)
    if parts.port is not None:
        authority += f':{parts.port}'
    return parts._replace(netloc=authority).geturl()


urlopen = _local_opener.open


class RoomError(ValueError):
    def __init__(self, status, message, reason=None):
        self.status, self.reason = status, reason
        super().__init__(f"Room HTTP {status}: {message}")


def post(url, data, timeout=20):
    req = Request(local_url(url), json.dumps(data, allow_nan=False).encode(), {"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as exc:
        with exc:
            try:
                error = json.load(exc)["error"]
            except (ValueError, KeyError, TypeError):
                error = {"message": exc.reason}
        raise RoomError(exc.code, error["message"], error.get("reason")) from None


def garage(key, work, url=ARENA):
    """Apply an operation or ordered list to the team's waiting-room build."""
    return post(url, dict(op="garage", key=key, do=work))["garage"]


class Agent:
    def __init__(self, key, url=ARENA):
        self.key, self.url = key.strip(), url

    def observe(self):
        view = post(self.url, dict(op="observe", key=self.key))
        try:
            view["jpeg"] = base64.b64decode(view.pop("image"), validate=True)
        except (ValueError, binascii.Error):
            view["jpeg"] = b""
        view["new_messages"] = [m for m in view["messages"] if m["seq"] > view["car"]["radio_ack"]]
        return view

    def act(self, view, action):
        """Bind this decision and its radio acknowledgement to the observed revision."""
        if not isinstance(action, dict):
            raise ValueError("A policy must return an action dictionary or None")
        fields = {"line", "mode", "pace", "controls", "pit", "reply"}
        if action.keys() - fields:
            raise ValueError(f"Unknown action fields: {sorted(action.keys()-fields)}")
        messages = view["new_messages"]
        ack = messages[-1]["seq"] if messages else view["car"]["radio_ack"]
        return post(self.url, dict(action, op="action", key=self.key, brief=True,race=view["race"],
                                   seq=view["car"]["action_seq"]+1, radio_ack=ack))


def drive(policy, key, url=ARENA, interval=.15):
    """Observe and act until classified. Re-observe after an ambiguous delivery."""
    agent = Agent(key, url)
    backoff = .25
    while True:
        try:
            view = agent.observe()
            if view["car"]["finish"] is not None:
                return view
            action = policy(view)
            if action is not None:
                agent.act(view, action)
        except RoomError as exc:
            if exc.status < 500 and exc.status!=429 and 'Room busy' not in str(exc) and 'Stale driver command' not in str(exc):
                raise
            print(exc, file=sys.stderr)
        except (URLError, TimeoutError, ConnectionError) as exc:
            print(f"Connection interrupted; observing again in {backoff:g} s ({exc})", file=sys.stderr)
        else:
            backoff = .25
            time.sleep(max(.05, interval))
            continue
        time.sleep(backoff)
        backoff = min(3., 2*backoff)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Drive using assisted controls and text telemetry.")
    parser.add_argument('--url', default=ARENA, help='room /arena endpoint')
    args = parser.parse_args()
    def cruise(view):
        car = view['car']
        print(f"{view['clock']:.1f} s  {car['section']}  {3.6*car['v']:.0f} km/h", flush=True)
        action = dict(line=0, pace=.97, mode='Balanced')
        if view['new_messages']:
            action['reply'] = 'Radio received. Holding balanced pace.'
        return action
    try:
        result = drive(cruise, getpass("Private driver key: "), args.url, interval=.8)
        print(result['car']['note'], result['car']['laps_done'])
    except (RoomError, KeyboardInterrupt) as exc:
        raise SystemExit(str(exc))
