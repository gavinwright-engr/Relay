"""Opt-in Lichess study export. OAuth credentials stay in the running process."""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

ORIGIN = 'https://lichess.org'
CLIENT = 'wrightec-relay-desktop'
STUDY_ID = re.compile(r'[A-Za-z0-9_-]{8}')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Studies:
    def __init__(self):
        self.guard = threading.RLock()
        self.pending = self.token = None
        self.username = self.message = ''
        self.studies = {}
        self.retry = 0

    def status(self):
        return dict(user=self.username, message=self.message, studies=self.studies.copy())

    def start(self, address):
        with self.guard:
            state = secrets.token_urlsafe(32)
            verifier = secrets.token_urlsafe(64)
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
            uri = 'http://' + address + '/lichess/callback'
            self.pending = state, verifier, uri, time.monotonic() + 600
            self.message = ''
            return ORIGIN + '/oauth?' + urlencode(dict(
                client_id=CLIENT, response_type='code', redirect_uri=uri, state=state,
                code_challenge=challenge, code_challenge_method='S256', scope='study:read study:write'))

    def disconnect(self):
        with self.guard:
            self.pending = self.token = None
            self.username = self.message = ''
            self.studies = {}

    def request(self, path, form=None, stream=False):
        if self.retry > time.monotonic():
            raise ValueError('Lichess asked Relay to wait. Try again in a minute.')
        headers = {'User-Agent': 'Wrightec-Relay/0.2 (github.com/gavinwright-engr/Relay)',
                   'Accept': 'application/x-ndjson' if stream else 'application/json'}
        if path != '/api/token':
            if not self.token:
                raise ValueError('Connect to Lichess first.')
            headers['Authorization'] = 'Bearer ' + self.token
        body = urlencode(form).encode() if form is not None else None
        try:
            req = Request(ORIGIN + path, data=body, headers=headers)
            with build_opener(NoRedirect).open(req, timeout=18) as response:
                if stream:
                    return [json.loads(line) for line in response if line.strip()]
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 429:
                self.retry = time.monotonic() + 65
                raise ValueError('Lichess rate limit. Wait a minute before retrying.') from None
            if exc.code == 401:
                self.disconnect()
                raise ValueError('Lichess authorization expired. Connect again.') from None
            if exc.code in (403, 404):
                raise ValueError('Check your study permissions and reconnect to Lichess.') from None
            raise ValueError('Lichess returned HTTP %d. Check the study before retrying.' % exc.code) from None
        except (OSError, ValueError):
            raise ValueError('Could not verify the Lichess response. Check your connection and study before retrying.') from None

    def finish(self, query):
        with self.guard:
            params = parse_qs(query)
            if not self.pending or not secrets.compare_digest(
                    params.get('state', [''])[0].encode(), self.pending[0].encode()):
                raise ValueError('Unknown or expired sign-in request. Return to Relay.')
            _, verifier, uri, expires = self.pending
            self.disconnect()
            try:
                if time.monotonic() > expires or not params.get('code'):
                    raise ValueError('Sign-in cancelled or expired. No game was sent.')
                result = self.request('/api/token', dict(
                    grant_type='authorization_code', code=params['code'][0],
                    client_id=CLIENT, redirect_uri=uri, code_verifier=verifier))
                self.token = result.get('access_token')
                name = self.request('/api/account').get('username', '')
                if not re.fullmatch(r'[A-Za-z0-9_-]+', name):
                    raise ValueError('Could not verify the Lichess account.')
                self.refresh(name)
                self.username = name
            except Exception as exc:
                self.disconnect()
                self.message = str(exc) if isinstance(exc, ValueError) else 'Could not connect to Lichess.'
                raise ValueError(self.message) from None

    def refresh(self, username=None):
        with self.guard:
            rows = self.request('/api/study/by/' + (username or self.username), stream=True)
            self.studies = {s['id']: s['name'] for s in sorted(rows, key=lambda x: x.get('updatedAt', 0), reverse=True)
                            if STUDY_ID.fullmatch(s.get('id', ''))}
            return self.status()

    def create(self, name):
        with self.guard:
            name = name.strip()
            if not 2 <= len(name) <= 100:
                raise ValueError('Choose a study name between 2 and 100 characters.')
            obj = self.request('/api/study', dict(
                name=name, visibility='private', computer='member', explorer='member',
                cloneable='owner', shareable='owner', chat='nobody', sticky='false', description='false'))
            sid = obj.get('id', '')
            if not STUDY_ID.fullmatch(sid):
                raise ValueError('No study ID returned. Check your studies before retrying.')
            self.studies = {sid: name, **self.studies}
            return sid

    def upload(self, sid, text, label, chess960):
        if sid not in self.studies:
            raise ValueError('Choose a study from this Lichess account.')
        form = dict(pgn=text, name=label[:100])
        if chess960:
            form['variant'] = 'chess960'
        answer = self.request('/api/study/' + sid + '/import-pgn', form)
        chapters = answer.get('chapters') or []
        if answer.get('error') or len(chapters) != 1 or not STUDY_ID.fullmatch(chapters[0].get('id', '')):
            raise ValueError('No confirmed chapter. Check the study and its 64-chapter limit before retrying.')
        return ORIGIN + '/study/' + sid + '/' + chapters[0]['id']
