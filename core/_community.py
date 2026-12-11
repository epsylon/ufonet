import base64, hashlib, hmac, json, os, time

def resolve_key(options=None):
    key = getattr(options, 'community_key', None) if options is not None else None
    if key:
        return key.encode('utf-8')
    key = os.environ.get('UFONET_COMMUNITY_KEY')
    if key:
        return key.encode('utf-8')
    key_file = os.path.join('core', 'json', 'community.key')
    try:
        with open(key_file) as f:
            stored = f.read().strip()
        if stored:
            return stored.encode('utf-8')
    except Exception:
        pass
    generated = base64.urlsafe_b64encode(os.urandom(32)).decode('ascii')
    try:
        os.makedirs(os.path.dirname(key_file), exist_ok=True)
        with open(key_file, 'w') as f:
            f.write(generated)
        os.chmod(key_file, 0o600)
    except Exception:
        pass
    return generated.encode('utf-8')

def clean(entries):
    from core._botnet import is_placeholder
    cleaned = []
    for entry in entries:
        if not isinstance(entry, str):
            continue
        entry = entry.strip()
        if not entry.startswith(('http://', 'https://')):
            continue
        if is_placeholder(entry):
            continue
        if any(char.isspace() or ord(char) < 32 for char in entry):
            continue
        if entry not in cleaned:
            cleaned.append(entry)
    return cleaned

def collect(zombies_file, cap=500):
    try:
        with open(zombies_file) as f:
            entries = [line.strip() for line in f if line.strip()]
    except Exception:
        entries = []
    return clean(entries)[:cap]

def envelope(key, ship, zombies):
    payload = json.dumps({"ship": str(ship).strip(), "ts": int(time.time()), "zombies": zombies}, sort_keys=True).encode('utf-8')
    signature = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return json.dumps({"payload": json.loads(payload), "sig": signature}).encode('utf-8')

def verify(key, envelope):
    if not isinstance(envelope, dict):
        return None
    payload = envelope.get('payload')
    signature = str(envelope.get('sig') or '')
    if not isinstance(payload, dict):
        return None
    canonical = json.dumps(payload, sort_keys=True).encode('utf-8')
    expected = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return None
    return payload

def merge(zombies_file, incoming, cap):
    try:
        with open(zombies_file) as f:
            existing = [line.strip() for line in f if line.strip()]
    except Exception:
        existing = []
    added = []
    for zombie in clean(incoming):
        if zombie in existing or zombie in added:
            continue
        added.append(zombie)
        if len(added) >= cap:
            break
    if added:
        tmp = zombies_file + '.tmp'
        with open(tmp, 'w') as f:
            f.write('\n'.join(existing + added) + '\n')
        os.replace(tmp, zombies_file)
    return added
