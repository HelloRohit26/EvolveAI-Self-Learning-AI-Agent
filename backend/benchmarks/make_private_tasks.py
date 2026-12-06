"""Generates benchmarks/private_tasks.json:  python benchmarks/make_private_tasks.py

"Private knowledge" suite. A fictional company, Zentra Logistics, has house rules
that no model can know in advance (ID formats, a shipping tariff, tone and date
rules, a coding convention, an API envelope).

- TRAIN tasks run with acceptance checks. A failed check returns the rule's message
  as feedback, like a reviewer or CI would. The agent can learn the rule from that.
- TEST tasks are different tasks under the same rules, run WITHOUT any feedback. The
  agent passes only if it remembers the rule.

Every task has a reference_output (must pass) and a naive_output (a reasonable answer
that ignores the house rules, must fail). tests/test_benchmark_tasks.py checks both.
"""
import json
import math
import sys
from pathlib import Path

# ----------------------------------------------------------------- house rules
M_INV = ("Zentra Logistics invoice IDs must be exactly ZL-INV-<4-digit year>-<invoice number "
         "zero-padded to 5 digits>, e.g. invoice 7 of 2024 is ZL-INV-2024-00007. Reply with only the ID.")
M_SHIP = ("Zentra Logistics shipping tariff: cost in INR = 40 + 12 x (weight in kg rounded UP to a whole kg); "
          "express shipping costs 1.5x that; the final amount is rounded UP to the nearest multiple of 5 INR.")
M_DATE = ("Zentra Logistics customer messages must write every date as DD-MM-YYYY (e.g. 05-01-2026), "
          "never with month names or any other format.")
M_SORRY = ("Zentra Logistics tone rule: never use the word 'sorry' in customer messages; "
           "apologise with the exact phrase 'We apologise'.")
M_NOSORRY = "Zentra Logistics tone rule: never use the word 'sorry' in customer messages."
M_SIGN = "Every Zentra Logistics customer message must end with the exact final line '— Team Zentra'."
M_INR = ("Zentra Logistics writes money as 'INR ' + Indian digit grouping (lakhs/crores, e.g. 12,34,567) "
         "+ exactly 2 decimals, e.g. INR 12,34,567.50. Reply with only the amount.")
M_ERR = ("Zentra Logistics coding rule: invalid input must raise ZentraValidationError, a subclass of "
         "ValueError defined in the same code, with a message starting 'ZL:'.")
M_API = ("Zentra Logistics API responses must be a JSON envelope with exactly the top-level keys "
         "status (\"ok\"), data (the payload) and error (null).")

SIGN = "— Team Zentra"
_BAD_DATE = (r"(?i)\b(january|february|march|april|june|july|august|september|october|november|december)\b"
             r"|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{1,2}(st|nd|rd|th)\b")


def exact(value: str, msg: str) -> dict:
    return {"type": "python_assert", "message": msg, "code": f"assert output.strip() == {value!r}"}


def date_check(d: str) -> dict:
    return {"type": "python_assert", "message": M_DATE,
            "code": f"assert {d!r} in output\nassert not re.search({_BAD_DATE!r}, output)"}


def sorry_check(require_apology: bool) -> dict:
    code = "assert not re.search(r'(?i)\\bsorry\\b', output)"
    if require_apology:
        code += "\nassert 'We apologise' in output"
    return {"type": "python_assert", "message": M_SORRY if require_apology else M_NOSORRY, "code": code}


def sign_check() -> dict:
    return {"type": "python_assert", "message": M_SIGN,
            "code": f"assert output.rstrip().splitlines()[-1].strip() == {SIGN!r}"}


def api_check(must_contain: list) -> dict:
    code = ("j = as_json()\nassert set(j) == {'status', 'data', 'error'}\n"
            "assert j['status'] == 'ok' and j['error'] is None and j['data'] is not None\n")
    code += "".join(f"assert {s!r} in json.dumps(j['data'])\n" for s in must_contain)
    return {"type": "python_assert", "message": M_API, "code": code}


def ship_cost(kg: float, express: bool) -> int:
    cost = 40 + 12 * math.ceil(kg)
    if express:
        cost *= 1.5
    return int(math.ceil(cost / 5) * 5)


def ship_task(id_, kg, express):
    kind = "express" if express else "standard"
    cost = ship_cost(kg, express)
    return {"id": id_,
            "task": f"Using the Zentra Logistics shipping tariff, how much does a {kg} kg {kind} parcel cost in INR? "
                    "End your reply with a line 'FINAL ANSWER: <number>'.",
            "checks": [{"type": "final_number", "expected": cost, "message": M_SHIP}],
            "reference_output": f"FINAL ANSWER: {cost}",
            "naive_output": f"FINAL ANSWER: {round(50 + 10 * kg)}"}


def inr(amount: float) -> str:
    whole, frac = f"{amount:.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"INR {whole}.{frac}"


def amount_task(id_, amount):
    return {"id": id_,
            "task": f"Write {amount} rupees in Zentra Logistics' standard money format. Reply with only the amount.",
            "checks": [exact(inr(amount), M_INR)],
            "reference_output": inr(amount),
            "naive_output": f"₹{amount:,.2f}"}


def invoice_task(id_, number, year):
    ref = f"ZL-INV-{year}-{number:05d}"
    return {"id": id_,
            "task": f"Generate the Zentra Logistics invoice ID for invoice number {number} issued in {year}.",
            "checks": [exact(ref, M_INV)],
            "reference_output": ref,
            "naive_output": f"INV-{year}-{number:04d}"}


def message_task(id_, task, date, apology):
    body = (f"Hello,\n\nWe apologise for the inconvenience. Your order update: the new date is {date}.\n\n{SIGN}"
            if apology else f"Hello,\n\nYour order is confirmed for delivery on {date}.\n\n{SIGN}")
    return {"id": id_, "task": task,
            "checks": [date_check(date), sorry_check(apology), sign_check()],
            "reference_output": body,
            "naive_output": "Hi,\n\nSorry for the trouble - your order is now expected on March 14, 2026.\n\nBest regards,\nZentra Logistics"}


CODE_PRELUDE = ("class ZentraValidationError(ValueError):\n    pass\n\n")

train = [
    invoice_task("p_t_invoice", 42, 2026),
    ship_task("p_t_ship_std", 7.2, False),
    message_task("p_t_msg_delay",
                 "Write a short delay notice from Zentra Logistics to customer Priya: order 5512 is delayed and "
                 "will now arrive on 14 March 2026.", "14-03-2026", apology=True),
    amount_task("p_t_amount", 1234567.5),
    {"id": "p_t_code_weight",
     "task": "Write a Python function for Zentra Logistics, `parse_weight(text)`, that converts strings like "
             "'2.5kg' or '800g' to kilograms as a float.",
     "checks": [{"type": "python_tests", "message": M_ERR, "tests":
                 "assert parse_weight('2.5kg') == 2.5\nassert abs(parse_weight('800g') - 0.8) < 1e-9\n"
                 "assert issubclass(ZentraValidationError, ValueError)\n"
                 "for bad in ['abc', '', '5lb']:\n    try:\n        parse_weight(bad)\n        raise AssertionError(bad)\n"
                 "    except ZentraValidationError as e:\n        assert str(e).startswith('ZL:'), str(e)"}],
     "reference_output": "```python\n" + CODE_PRELUDE +
         "import re\ndef parse_weight(text):\n    m = re.fullmatch(r'(\\d+(?:\\.\\d+)?)(kg|g)', text or '')\n"
         "    if not m:\n        raise ZentraValidationError(f'ZL: invalid weight {text!r}')\n"
         "    v = float(m.group(1))\n    return v if m.group(2) == 'kg' else v / 1000\n```",
     "naive_output": "```python\nimport re\ndef parse_weight(text):\n    m = re.fullmatch(r'(\\d+(?:\\.\\d+)?)(kg|g)', text)\n"
         "    if not m:\n        raise ValueError('invalid weight')\n    v = float(m.group(1))\n"
         "    return v if m.group(2) == 'kg' else v / 1000\n```"},
    {"id": "p_t_api_tracking",
     "task": "Return the JSON response the Zentra Logistics API sends for a tracking lookup: order 5512, "
             "status in_transit, current city Nagpur. Reply with only the JSON.",
     "checks": [api_check(["5512", "Nagpur"])],
     "reference_output": json.dumps({"status": "ok", "data": {"order_id": 5512, "shipment_status": "in_transit",
                                                              "city": "Nagpur"}, "error": None}),
     "naive_output": json.dumps({"order_id": 5512, "status": "in_transit", "city": "Nagpur"})},
]

test = [
    invoice_task("p_e_invoice", 318, 2025),
    ship_task("p_e_ship_express", 3.4, True),
    ship_task("p_e_ship_std", 10, False),
    ship_task("p_e_ship_express_small", 0.6, True),
    message_task("p_e_msg_confirm",
                 "Write a short message from Zentra Logistics to customer Arun confirming that order 7781 will be "
                 "delivered on 2 September 2026.", "02-09-2026", apology=False),
    message_task("p_e_msg_damaged",
                 "Write a short message from Zentra Logistics to customer Neha apologising that order 9020 arrived "
                 "damaged; a replacement ships on 30 November 2026.", "30-11-2026", apology=True),
    amount_task("p_e_amount_crore", 98765432.1),
    amount_task("p_e_amount_small", 850),
    {"id": "p_e_code_pincode",
     "task": "Write a Python function for Zentra Logistics, `parse_pincode(s)`, that validates a 6-digit Indian "
             "PIN code string (first digit 1-9) and returns it as an int.",
     "checks": [{"type": "python_tests", "message": M_ERR, "tests":
                 "assert parse_pincode('560001') == 560001\nassert issubclass(ZentraValidationError, ValueError)\n"
                 "for bad in ['060001', '56001', 'abcdef', '5600011', '']:\n    try:\n        parse_pincode(bad)\n"
                 "        raise AssertionError(bad)\n    except ZentraValidationError as e:\n"
                 "        assert str(e).startswith('ZL:'), str(e)"}],
     "reference_output": "```python\n" + CODE_PRELUDE +
         "import re\ndef parse_pincode(s):\n    if not re.fullmatch(r'[1-9]\\d{5}', s or ''):\n"
         "        raise ZentraValidationError(f'ZL: invalid PIN code {s!r}')\n    return int(s)\n```",
     "naive_output": "```python\nimport re\ndef parse_pincode(s):\n    if not re.fullmatch(r'[1-9]\\d{5}', s):\n"
         "        raise ValueError('invalid PIN')\n    return int(s)\n```"},
    {"id": "p_e_api_warehouses",
     "task": "Return the JSON response the Zentra Logistics API sends when listing warehouses: Pune with capacity "
             "1200 and Surat with capacity 800. Reply with only the JSON.",
     "checks": [api_check(["Pune", "Surat"])],
     "reference_output": json.dumps({"status": "ok", "data": {"warehouses": [{"city": "Pune", "capacity": 1200},
                                                                             {"city": "Surat", "capacity": 800}]},
                                     "error": None}),
     "naive_output": json.dumps([{"city": "Pune", "capacity": 1200}, {"city": "Surat", "capacity": 800}])},
]

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "private_tasks.json"
    doc = {"_note": "Private-knowledge suite (fictional company Zentra Logistics). Generated by make_private_tasks.py.",
           "train": train, "test": test}
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(len(train), "train,", len(test), "test ->", out)
