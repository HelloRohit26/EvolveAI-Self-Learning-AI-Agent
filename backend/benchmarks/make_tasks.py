"""Generates benchmarks/tasks.json:  python benchmarks/make_tasks.py benchmarks/tasks.json
Numeric answers come from reference_code; code tasks carry a reference solution so
the tests themselves are validated (tests/test_benchmark_tasks.py). Edit THIS file to add tasks."""
import json, subprocess, sys

FA = " End your reply with a line 'FINAL ANSWER: <number>'."

def num(id_, task, ref, tol=None):
    out = subprocess.run([sys.executable, "-c", ref], capture_output=True, text=True, check=True).stdout.strip()
    val = float(out); val = int(val) if val.is_integer() else val
    chk = {"type": "final_number", "expected": val}
    if tol: chk["tolerance"] = tol
    return {"id": id_, "task": task + FA, "check": chk, "reference_code": ref}

def code(id_, task, tests, ref):
    return {"id": id_, "task": task, "check": {"type": "python_tests", "tests": tests}, "reference": ref}

DS = "ds=lambda n: sum(map(int,str(n)))\n"
F13 = "import datetime as dt\nf=lambda a,b: sum(1 for y in range(a,b+1) for m in range(1,13) if dt.date(y,m,13).weekday()==4)\n"
COL = "def col(n):\n c=0\n while n!=1:\n  n=n//2 if n%2==0 else 3*n+1; c+=1\n return c\n"

train = [
    num("t_math_digitsum", "How many integers from 1 to 10000 (inclusive) have a digit sum of exactly 17?",
        DS + "print(sum(1 for n in range(1,10001) if ds(n)==17))"),
    num("t_math_interest", "$12,500 is invested at 6.8% annual interest compounded monthly. What is the balance after 7 years, in dollars rounded to cents?",
        "print(round(12500*(1+0.068/12)**84,2))", tol=0.01),
    num("t_math_fri13", "How many Friday-the-13ths are there from 1 January 2000 to 31 December 2015 (inclusive)?",
        F13 + "print(f(2000,2015))"),
    num("t_math_prob", "Two fair dice are rolled 3 times. What is the probability that a sum of 7 appears at least once? Round to 4 decimals.",
        "print(round(1-(5/6)**3,4))", tol=0.0001),
    num("t_math_collatz", "Starting from 27, how many steps of the Collatz rule (n/2 if even, 3n+1 if odd) does it take to reach 1?",
        COL + "print(col(27))"),
    num("t_math_letters", "How many times does the letter 's' (case-insensitive) appear in: 'Mississippi sisters sell seashells by the seashore, says Sam'?",
        "print('Mississippi sisters sell seashells by the seashore, says Sam'.lower().count('s'))"),

    code("t_code_duration",
         "Write a Python function `parse_duration(s)` that converts strings like '1h30m15s', '45s', '2h', '1h5s' into total seconds (int). Units h, m, s appear at most once and in that order. Raise ValueError for empty or malformed input.",
         "assert parse_duration('1h30m15s') == 5415\nassert parse_duration('45s') == 45\nassert parse_duration('2h') == 7200\nassert parse_duration('1h5s') == 3605\nfor bad in ['', '5x', 'm', '1s1h', 'h1']:\n    try:\n        parse_duration(bad)\n        raise AssertionError(bad)\n    except ValueError:\n        pass",
         "import re\ndef parse_duration(s):\n    m = re.fullmatch(r'(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?', s or '')\n    if not s or not m:\n        raise ValueError(s)\n    h, mi, se = (int(x) if x else 0 for x in m.groups())\n    return h*3600 + mi*60 + se"),
    code("t_code_ipv4",
         "Write a Python function `valid_ipv4(s)` returning True only for a valid dotted-decimal IPv4 address: exactly 4 parts, each 0-255, digits only, no leading zeros (except '0' itself), no whitespace.",
         "assert valid_ipv4('192.168.1.1')\nassert valid_ipv4('0.0.0.0')\nassert not valid_ipv4('256.1.1.1')\nassert not valid_ipv4('01.1.1.1')\nassert not valid_ipv4('1.1.1')\nassert not valid_ipv4(' 1.1.1.1')\nassert not valid_ipv4('1.1.1.-1')\nassert not valid_ipv4('1..1.1')\nassert not valid_ipv4('1.1.1.1.')",
         "def valid_ipv4(s):\n    parts = s.split('.')\n    if len(parts) != 4: return False\n    for p in parts:\n        if not p.isdigit() or not p.isascii(): return False\n        if len(p) > 1 and p[0] == '0': return False\n        if int(p) > 255: return False\n    return True"),
    code("t_code_flatten",
         "Write a Python function `flatten(nested)` that flattens arbitrarily nested lists and tuples into a flat list, keeping strings intact (do not split them into characters).",
         "assert flatten([1, [2, (3, [4])], 'ab', []]) == [1, 2, 3, 4, 'ab']\nassert flatten([]) == []\nassert flatten([[[['x']]]]) == ['x']\nassert flatten((1, 2)) == [1, 2]",
         "def flatten(nested):\n    out = []\n    for x in nested:\n        if isinstance(x, (list, tuple)): out.extend(flatten(x))\n        else: out.append(x)\n    return out"),
    code("t_code_rle",
         "Write a Python function `rle_encode(s)` doing run-length encoding as count followed by character, e.g. 'aaabccdddd' -> '3a1b2c4d'. Empty string returns ''.",
         "assert rle_encode('aaabccdddd') == '3a1b2c4d'\nassert rle_encode('') == ''\nassert rle_encode('a') == '1a'\nassert rle_encode('a'*12 + 'b') == '12a1b'\nassert rle_encode('abab') == '1a1b1a1b'",
         "def rle_encode(s):\n    out = []\n    i = 0\n    while i < len(s):\n        j = i\n        while j < len(s) and s[j] == s[i]: j += 1\n        out.append(f'{j-i}{s[i]}')\n        i = j\n    return ''.join(out)"),
    code("t_code_lru",
         "Write a Python class `LRUCache(capacity)` with `get(key)` (returns -1 if missing) and `put(key, value)`, evicting the least recently used key when over capacity. Both get and put count as use.",
         "c = LRUCache(2)\nc.put(1, 1); c.put(2, 2)\nassert c.get(1) == 1\nc.put(3, 3)\nassert c.get(2) == -1\nc.put(1, 10)\nc.put(4, 4)\nassert c.get(3) == -1\nassert c.get(1) == 10\nassert c.get(4) == 4",
         "from collections import OrderedDict\nclass LRUCache:\n    def __init__(self, capacity):\n        self.cap = capacity; self.d = OrderedDict()\n    def get(self, key):\n        if key not in self.d: return -1\n        self.d.move_to_end(key); return self.d[key]\n    def put(self, key, value):\n        self.d[key] = value; self.d.move_to_end(key)\n        if len(self.d) > self.cap: self.d.popitem(last=False)"),

    {"id": "t_fmt_json", "task": "Extract a JSON object with keys name (string), age (integer) and city (string) from: 'Meera, 29, lives in Pune.' Reply with only the JSON.",
     "check": {"type": "json_equals", "expected": {"name": "Meera", "age": 29, "city": "Pune"}}},
    {"id": "t_fmt_words", "task": "Describe the sun in exactly 4 words. Reply with only those 4 words and no punctuation.",
     "check": {"type": "regex", "pattern": "^\\s*[A-Za-z]+(\\s+[A-Za-z]+){3}\\s*$"}},
]

test = [
    num("e_math_digitsum", "How many integers from 1 to 100000 (inclusive) have a digit sum of exactly 20?",
        DS + "print(sum(1 for n in range(1,100001) if ds(n)==20))"),
    num("e_math_interest", "$8,000 is invested at 5.5% annual interest compounded quarterly. What is the balance after 10 years, in dollars rounded to cents?",
        "print(round(8000*(1+0.055/4)**40,2))", tol=0.01),
    num("e_math_fri13", "How many Friday-the-13ths are there from 1 January 2016 to 31 December 2030 (inclusive)?",
        F13 + "print(f(2016,2030))"),
    num("e_math_prob", "A fair die is rolled 4 times. What is the probability of getting at least one six? Round to 4 decimals.",
        "print(round(1-(5/6)**4,4))", tol=0.0001),
    num("e_math_collatz", "Starting from 97, how many steps of the Collatz rule (n/2 if even, 3n+1 if odd) does it take to reach 1?",
        COL + "print(col(97))"),
    num("e_math_letters", "How many times does the letter 'r' (case-insensitive) appear in: 'Strawberry farmers rarely carry rare red berries across the river during spring'?",
        "print('Strawberry farmers rarely carry rare red berries across the river during spring'.lower().count('r'))"),
    num("e_math_weekdays", "How many weekdays (Monday-Friday) are there from 2 January 2026 to 31 March 2026, both inclusive? Ignore public holidays.",
        "import datetime as dt\nd=dt.date(2026,1,2);e=dt.date(2026,3,31);c=0\nwhile d<=e:\n c+=d.weekday()<5; d+=dt.timedelta(1)\nprint(c)"),
    num("e_math_leap", "How many leap years are there from 2001 to 2400 inclusive, using Gregorian calendar rules?",
        "print(sum(1 for y in range(2001,2401) if (y%4==0 and y%100!=0) or y%400==0))"),

    code("e_code_duration",
         "Write a Python function `parse_duration_v2(s)` that converts durations like '1d 2h', '3D4M', '90s', '1h 30m 5s' into total seconds (int). Units d, h, m, s (case-insensitive), each at most once and in that order, optional spaces between parts. Raise ValueError for empty, negative, repeated-unit or malformed input.",
         "assert parse_duration_v2('1d 2h') == 93600\nassert parse_duration_v2('3D4M') == 259440\nassert parse_duration_v2('90s') == 90\nassert parse_duration_v2('1h 30m 5s') == 5405\nfor bad in ['', '   ', '1h1h', '-1h', '5m2h', '1x', 'd']:\n    try:\n        parse_duration_v2(bad)\n        raise AssertionError(bad)\n    except ValueError:\n        pass",
         "import re\ndef parse_duration_v2(s):\n    m = re.fullmatch(r'\\s*(?:(\\d+)d\\s*)?(?:(\\d+)h\\s*)?(?:(\\d+)m\\s*)?(?:(\\d+)s\\s*)?', (s or '').lower())\n    if not m or not any(m.groups()):\n        raise ValueError(s)\n    d, h, mi, se = (int(x) if x else 0 for x in m.groups())\n    return d*86400 + h*3600 + mi*60 + se"),
    code("e_code_cidr",
         "Write a Python function `valid_cidr(s)` returning True only for a valid IPv4 network in CIDR form 'a.b.c.d/p': valid IPv4 (parts 0-255, digits only, no leading zeros), prefix 0-32, and no host bits set (e.g. '10.0.0.1/8' is invalid). Do not use the ipaddress module.",
         "assert valid_cidr('10.0.0.0/8')\nassert valid_cidr('192.168.1.0/24')\nassert valid_cidr('0.0.0.0/0')\nassert valid_cidr('192.168.1.7/32')\nassert not valid_cidr('10.0.0.1/8')\nassert not valid_cidr('192.168.1.0/33')\nassert not valid_cidr('256.0.0.0/8')\nassert not valid_cidr('01.0.0.0/8')\nassert not valid_cidr('192.168.1.0')\nassert not valid_cidr('192.168.1.0/')\nassert not valid_cidr('192.168.1.128/24')",
         "def valid_cidr(s):\n    if s.count('/') != 1: return False\n    ip, p = s.split('/')\n    if not p.isdigit() or not p.isascii() or int(p) > 32: return False\n    parts = ip.split('.')\n    if len(parts) != 4: return False\n    n = 0\n    for x in parts:\n        if not x.isdigit() or not x.isascii() or (len(x) > 1 and x[0] == '0') or int(x) > 255: return False\n        n = n*256 + int(x)\n    host_bits = 32 - int(p)\n    return n & ((1 << host_bits) - 1) == 0"),
    code("e_code_semver",
         "Write a Python function `compare_semver(a, b)` returning -1, 0 or 1 following Semantic Versioning 2.0.0 precedence, including pre-release identifiers (e.g. '1.0.0-alpha' < '1.0.0-alpha.1' < '1.0.0-beta' < '1.0.0') and ignoring build metadata after '+'.",
         "assert compare_semver('1.0.0', '1.0.0') == 0\nassert compare_semver('1.0.0', '2.0.0') == -1\nassert compare_semver('1.10.0', '1.9.0') == 1\nassert compare_semver('1.0.0-alpha', '1.0.0') == -1\nassert compare_semver('1.0.0-alpha', '1.0.0-alpha.1') == -1\nassert compare_semver('1.0.0-alpha.1', '1.0.0-alpha.beta') == -1\nassert compare_semver('1.0.0-beta.2', '1.0.0-beta.11') == -1\nassert compare_semver('1.0.0-rc.1', '1.0.0-beta.11') == 1\nassert compare_semver('1.0.0+build.5', '1.0.0+build.9') == 0",
         "def compare_semver(a, b):\n    def key(v):\n        v = v.split('+')[0]\n        core, _, pre = v.partition('-')\n        nums = tuple(int(x) for x in core.split('.'))\n        if not pre: return nums, (1,)\n        ids = tuple((0, int(x), '') if x.isdigit() else (1, 0, x) for x in pre.split('.'))\n        return nums, (0, ids)\n    ka, kb = key(a), key(b)\n    return (ka > kb) - (ka < kb)"),
    code("e_code_deepget",
         "Write a Python function `deep_get(data, path, default=None)` that reads nested dicts/lists with paths like 'a.b[0].c' or 'items[2]' and returns default if any part is missing, out of range, or the wrong type.",
         "d = {'a': {'b': [{'c': 5}, {'c': 6}]}, 'items': [1, 2, 3], 'x': None}\nassert deep_get(d, 'a.b[0].c') == 5\nassert deep_get(d, 'a.b[1].c') == 6\nassert deep_get(d, 'items[2]') == 3\nassert deep_get(d, 'items[5]', 'NA') == 'NA'\nassert deep_get(d, 'a.z.c', 0) == 0\nassert deep_get(d, 'items.a', 'NA') == 'NA'\nassert deep_get(d, 'x', 'NA') is None\nassert deep_get(d, 'a.b[0].c.d', 'NA') == 'NA'",
         "import re\ndef deep_get(data, path, default=None):\n    cur = data\n    for key, idx in re.findall(r'([^.\\[\\]]+)|\\[(\\d+)\\]', path):\n        if key:\n            if not isinstance(cur, dict) or key not in cur: return default\n            cur = cur[key]\n        else:\n            i = int(idx)\n            if not isinstance(cur, list) or i >= len(cur): return default\n            cur = cur[i]\n    return cur"),
    code("e_code_rle_decode",
         "Write a Python function `rle_decode(s)` that decodes run-length strings of count-then-character, e.g. '3a1b12c' -> 'aaab' + 12 'c's. Counts may have several digits. Empty string returns ''. Raise ValueError if the input is malformed (e.g. 'a3', '3', '0a').",
         "assert rle_decode('3a1b12c') == 'aaab' + 'c'*12\nassert rle_decode('') == ''\nassert rle_decode('1x') == 'x'\nfor bad in ['a3', '3', '0a', '2a3']:\n    try:\n        rle_decode(bad)\n        raise AssertionError(bad)\n    except ValueError:\n        pass",
         "import re\ndef rle_decode(s):\n    if s == '': return ''\n    if not re.fullmatch(r'(?:[1-9]\\d*\\D)+', s): raise ValueError(s)\n    return ''.join(c*int(n) for n, c in re.findall(r'(\\d+)(\\D)', s))"),
    code("e_code_topk",
         "Write a Python function `top_k_words(text, k)` returning the k most frequent words as a list. Lowercase the text; a word is a run of letters a-z. Sort by frequency (highest first), break ties alphabetically.",
         "t = 'The cat and the hat. THE end; and a cat!'\nassert top_k_words(t, 2) == ['the', 'and']\nassert top_k_words(t, 3) == ['the', 'and', 'cat']\nassert top_k_words('', 3) == []\nassert top_k_words(\"it's it's\", 1) == ['it']",
         "import re\nfrom collections import Counter\ndef top_k_words(text, k):\n    c = Counter(re.findall(r'[a-z]+', text.lower()))\n    return [w for w, _ in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:k]]"),
    code("e_code_roman",
         "Write a Python function `int_to_roman(n)` converting 1-3999 to Roman numerals using subtractive notation. Raise ValueError outside that range or for non-integers (including bool).",
         "assert int_to_roman(1994) == 'MCMXCIV'\nassert int_to_roman(3999) == 'MMMCMXCIX'\nassert int_to_roman(4) == 'IV'\nassert int_to_roman(444) == 'CDXLIV'\nfor bad in [0, 4000, -5, 2.5, True]:\n    try:\n        int_to_roman(bad)\n        raise AssertionError(bad)\n    except ValueError:\n        pass",
         "def int_to_roman(n):\n    if type(n) is not int or not 1 <= n <= 3999: raise ValueError(n)\n    out = ''\n    for v, s in [(1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')]:\n        while n >= v: out += s; n -= v\n    return out"),
    code("e_code_timemap",
         "Write a Python class `TimeMap` with `set(key, value, timestamp)` and `get(key, timestamp)` that returns the value set for key at the largest timestamp <= the given timestamp, or '' if none. Timestamps for a key may arrive out of order.",
         "tm = TimeMap()\ntm.set('a', 'x', 10)\ntm.set('a', 'y', 5)\ntm.set('a', 'z', 20)\nassert tm.get('a', 4) == ''\nassert tm.get('a', 5) == 'y'\nassert tm.get('a', 15) == 'x'\nassert tm.get('a', 99) == 'z'\nassert tm.get('b', 10) == ''",
         "import bisect\nclass TimeMap:\n    def __init__(self): self.d = {}\n    def set(self, key, value, timestamp):\n        bisect.insort(self.d.setdefault(key, []), (timestamp, value))\n    def get(self, key, timestamp):\n        arr = self.d.get(key, [])\n        i = bisect.bisect_right([t for t, _ in arr], timestamp)\n        return arr[i-1][1] if i else ''"),

    {"id": "e_fmt_json", "task": "Extract a JSON object with keys name (string), age (integer), profession (string) and city (string) from: 'Arjun Rao is a 41 year old engineer from Kochi.' Reply with only the JSON.",
     "check": {"type": "json_equals", "expected": {"name": "Arjun Rao", "age": 41, "profession": "engineer", "city": "Kochi"}}},
    {"id": "e_fmt_words", "task": "Describe the ocean in exactly 5 words. Reply with only those 5 words and no punctuation.",
     "check": {"type": "regex", "pattern": "^\\s*[A-Za-z]+(\\s+[A-Za-z]+){4}\\s*$"}},
]

doc = {"_note": "Generated with ground-truth answers. Numeric answers are computed from reference_code; code tasks include a reference solution that must pass its own tests (see tests/test_benchmark_tasks.py). Train/test tasks are similar in kind so lessons can transfer.",
       "train": train, "test": test}
json.dump(doc, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print(len(train), "train,", len(test), "test")
