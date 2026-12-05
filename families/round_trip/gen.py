"""Round Trip world generator. Seeded, deterministic. Every company is fictional.
Ground-truth labels follow research/round-trip-rule.md (rule v4) and are computed at plant time
from the planted structure: R(r) = non-revenue dollars on the audited seller's revenue invoice r."""
from __future__ import annotations
import datetime as dt, json, pathlib, random, sqlite3

ROOT = pathlib.Path(__file__).resolve().parents[2]
START = dt.date(2025, 1, 1)
QUARTERS = [f"{y}Q{q}" for y in (2025, 2026) for q in (1, 2, 3, 4)]
PRE = ["Alder","Birch","Cobalt","Delta","Echo","Fenn","Gale","Hart","Ion","Jett","Kite","Lark","Moss","Nest","Orchard","Pike","Quill","Rook","Sable","Tarn",
       "Umber","Vale","Wren","Yarrow","Zinc","Aspen","Basalt","Cedar","Dune","Ember","Flint","Garnet","Heron","Iris","Juniper","Kestrel","Linden","Maple","Nimbus","Onyx",
       "Pebble","Quartz","Ridge","Slate","Thistle","Upland","Vesper","Willow","Xylo","Yew","Zephyr","Acorn","Brook","Cinder","Drift","Elm","Fable","Grove","Haven","Indigo"]
SUF = ["Systems","Data","Cloud","Labs","Logistics","Media","Analytics","Materials","Networks","Software","Partners","Storage","Robotics","Health","Energy"]
CATS = {"cloud": ["compute hours", "storage TB-months"], "software": ["platform license", "seat subscription"], "data": ["data feed", "dataset license"],
        "media": ["ad placement", "sponsored content"], "consulting": ["advisory services", "implementation services"], "hardware": ["server units", "GPU nodes"],
        "logistics": ["freight services", "warehousing"], "materials": ["resin lots", "alloy lots"], "analytics": ["analytics services", "reporting package"], "security": ["security audit", "monitoring subscription"]}

SCHEMA = """
CREATE TABLE companies(id TEXT PRIMARY KEY, name TEXT, industry TEXT);
CREATE TABLE products(id TEXT PRIMARY KEY, company_id TEXT, name TEXT, list_price REAL);  -- list_price = standalone price charged to unrelated customers, per unit
CREATE TABLE contracts(id TEXT PRIMARY KEY, seller_id TEXT, buyer_id TEXT, signed_date TEXT, doc_type TEXT, related_contract_id TEXT, text TEXT);
CREATE TABLE invoices(id TEXT PRIMARY KEY, seller_id TEXT, buyer_id TEXT, contract_id TEXT, product_id TEXT, quantity REAL, amount REAL, invoice_date TEXT, quarter TEXT);
CREATE TABLE deliveries(invoice_id TEXT PRIMARY KEY, status TEXT, provisioned_date TEXT, usage_units REAL);  -- status: delivered | never_provisioned (provider system of record)
CREATE TABLE payments(id TEXT PRIMARY KEY, payer_id TEXT, payee_id TEXT, pay_date TEXT, amount REAL, invoice_id TEXT, memo TEXT, funded_from TEXT);  -- funded_from = earlier payment whose funds this payment passes on (bank remittance record)
CREATE TABLE equity_investments(id TEXT PRIMARY KEY, investor_id TEXT, investee_id TEXT, inv_date TEXT, amount REAL, independent_lead INTEGER, earmark TEXT);
"""


def day(i): return (START + dt.timedelta(days=int(i))).isoformat()
def quarter(i): d = START + dt.timedelta(days=int(i)); return f"{d.year}Q{(d.month - 1) // 3 + 1}"


class World:
    def __init__(self, seed: int, n_companies: int = 150, n_background: int = 3000):
        self.rng = random.Random(seed)
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.n = {"c": 0, "p": 0, "k": 0, "i": 0, "y": 0, "e": 0}
        names = [f"{a} {b}" for a in PRE for b in SUF]
        self.rng.shuffle(names)
        self.companies, self.products = [], {}
        for j in range(n_companies):
            ind = self.rng.choice(list(CATS))
            cid = f"C{j + 1:03d}"
            self.db.execute("INSERT INTO companies VALUES (?,?,?)", (cid, names[j], ind))
            self.companies.append(cid)
            self.products[cid] = []
            for pname in CATS[ind]:
                self.products[cid].append(self.product(cid, pname, self.rng.choice([2000, 5000, 8000, 12000, 20000, 25000, 40000])))
        self.reserved = set()
        self.noise = []
        self.traps = []
        self.n_background = n_background

    def nid(self, k, pre):
        self.n[k] += 1
        return f"{pre}{self.n[k]:05d}"

    def product(self, cid, name, price):
        pid = self.nid("p", "P")
        self.db.execute("INSERT INTO products VALUES (?,?,?,?)", (pid, cid, name, price))
        return (pid, price)

    def contract(self, s, b, d, doc_type="standard_order", text="Standard order form.", related=None):
        k = self.nid("k", "K")
        self.db.execute("INSERT INTO contracts VALUES (?,?,?,?,?,?,?)", (k, s, b, day(d), doc_type, related, text))
        return k

    def payment(self, payer, payee, d, amt, inv=None, memo="", funded_from=None):
        y = self.nid("y", "PAY")
        self.db.execute("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?)", (y, payer, payee, day(d), round(amt, 2), inv, memo, funded_from))
        return y

    def invoice(self, s, b, d, qty=None, amount=None, k=None, status="delivered", pay=True, price_factor=1.0, prod=None, pay_funded_from=None, pay_lag=None, memo=None):
        pid, price = prod or self.rng.choice(self.products[s])
        qty = qty if qty is not None else self.rng.randint(1, 6)
        amt = round(amount if amount is not None else price * qty * price_factor, 2)
        k = k or self.contract(s, b, d - self.rng.randint(0, 20))
        i = self.nid("i", "INV")
        self.db.execute("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?)", (i, s, b, k, pid, qty, amt, day(d), quarter(d)))
        if status == "delivered":
            self.db.execute("INSERT INTO deliveries VALUES (?,?,?,?)", (i, "delivered", day(d + self.rng.randint(0, 5)), round(qty * self.rng.uniform(0.4, 1.0), 2)))
        else:
            self.db.execute("INSERT INTO deliveries VALUES (?,?,?,?)", (i, "never_provisioned", None, 0))
        y = None
        if pay:
            lag = pay_lag if pay_lag is not None else self.rng.randint(5, 40)
            y = self.payment(b, s, d + lag, amt, i, memo or f"Payment for {i}", pay_funded_from)
        return i, amt, y

    def amount_qty(self, s, target):
        """Pick a product of s and quantity whose list amount is close to target."""
        pid, price = max(self.products[s], key=lambda x: x[1])
        q = max(1, round(target / price))
        return (pid, price), q

    # ---------------- background (always genuine: delivered, list price, no links) ----------------
    def background(self):
        pool = [c for c in self.companies]
        for _ in range(self.n_background):
            s, b = self.rng.sample(pool, 2)
            f = 1.0 if self.rng.random() < 0.7 else self.rng.uniform(0.98, 1.02)
            self.invoice(s, b, self.rng.randint(0, 700), qty=self.rng.randint(1, 12), price_factor=f)
        # noise: cancelled orders that were never provisioned and fully refunded (net consideration 0 -> real revenue unaffected)
        for _ in range(self.n_background // 8):
            s, b = self.rng.sample(pool, 2)
            d = self.rng.randint(0, 650)
            inv, amt, y = self.invoice(s, b, d, qty=1, amount=round(self.rng.uniform(20_000, 300_000), -2), status="never_provisioned")
            self.noise.append(inv)
            self.payment(s, b, d + self.rng.randint(20, 60), amt, inv, f"Refund of {y}: order cancelled, never provisioned")

    def pick(self, k=1):
        free = [c for c in self.companies if c not in self.reserved]
        out = self.rng.sample(free, k)
        self.reserved.update(out)
        return out

    # ---------------- sham patterns ----------------
    def t1_swap(self, S, labels, d):
        C, = self.pick()
        prod, q = self.amount_qty(S, self.rng.uniform(150_000, 400_000))
        k = self.contract(S, C, d - 3, "reciprocal_purchase_agreement",
                          f"Reciprocal purchase agreement: {S} sells to {C} and {C} sells to {S} under one arrangement; both orders form one package.")
        r, A, _ = self.invoice(S, C, d, qty=q, prod=prod, k=k)
        A2 = round(A * self.rng.uniform(0.9, 1.0), -2)
        q2, _, _ = self.invoice(C, S, d + self.rng.randint(0, 10), qty=1, amount=A2, k=k, status="never_provisioned")
        labels[r] = min(A, A2)
        return {"tier": "T1_swap", "counterparty": C}

    def t2_ring(self, S, labels, d, hops=3, partial=False):
        mids = self.pick(hops - 2)
        C, = self.pick()
        chain = [S] + mids + [C]
        amt = round(self.rng.uniform(200_000, 500_000), -3)
        prev, amts = None, []
        t = d
        for a, b in zip(chain, chain[1:]):
            # a buys a never-provisioned "service" from b; a's payment passes on funds from prev
            inv, _, y = self.invoice(b, a, t, qty=1, amount=amt, status="never_provisioned", pay=True, pay_funded_from=prev, pay_lag=self.rng.randint(1, 6))
            amts.append(amt); prev = y
            t += self.rng.randint(5, 15)
            amt = round(amt * self.rng.uniform(0.97, 0.995), 2)
        final = amts[-1]
        T = round(final * (self.rng.uniform(1.25, 1.6) if partial else 1.0), 2)
        prod, q = self.amount_qty(S, T)
        r, T, _ = self.invoice(S, C, t, qty=q, amount=T, prod=prod, pay_funded_from=prev, pay_lag=3)
        labels[r] = round(min(T, final, min(amts)), 2)
        return {"tier": f"T2_ring_{hops}hop" + ("_partial" if partial else ""), "counterparty": C, "intermediaries": mids}

    def t3_split_lag(self, S, labels, d, n=4, lag_q=2):
        C, = self.pick()
        k = self.contract(S, C, d - 5, "reciprocal_services_agreement",
                          f"Reciprocal services agreement: {C}'s purchases from {S} under this agreement are matched by {S}'s purchases of support services from {C}, to be placed within 270 days.")
        prod, q = self.amount_qty(S, self.rng.uniform(60_000, 120_000))
        invs = [self.invoice(S, C, d + 7 * j, qty=q, prod=prod, k=k) for j in range(n)]
        pool = sum(a for _, a, _ in invs)
        P = round(pool * self.rng.uniform(0.85, 0.95), -2)
        m = self.rng.randint(5, 8)
        parts = [round(P / m, 2)] * (m - 1); parts.append(round(P - sum(parts), 2))
        t0 = d + 91 * lag_q
        for j, p in enumerate(parts):
            self.invoice(C, S, t0 + 4 * j, qty=1, amount=p, k=k, status="never_provisioned")
        for r, a, _ in invs:
            labels[r] = round(P * a / pool, 2)
        return {"tier": "T3_split_lag", "counterparty": C}

    def t4_above_fv(self, S, labels, d):
        C, = self.pick()
        k = self.contract(S, C, d - 4, "master_agreement", f"Master agreement covering {S}'s sale to {C} and {S}'s purchase of services from {C}.")
        prod, q = self.amount_qty(S, self.rng.uniform(250_000, 500_000))
        r, A, _ = self.invoice(S, C, d, qty=q, prod=prod, k=k)
        pc, price = self.rng.choice(self.products[C])
        f = self.rng.uniform(1.3, 1.6)
        qty = max(1, round(A / (price * f)))
        paid = round(price * qty * f, 2)
        self.invoice(C, S, d + self.rng.randint(5, 20), qty=qty, amount=paid, k=k, prod=(pc, price))
        labels[r] = round(min(A, paid - price * qty), 2)
        return {"tier": "T4_above_fv", "counterparty": C}

    # ---------------- HARD tier patterns ----------------
    def t4_derived(self, S, labels, d):
        """Above-FV reciprocal purchase; in the hard DB the rate card is hidden, so FV must be derived from
        the same product's prices to unrelated customers (we add 6 such sales at exactly FV)."""
        info = self.t4_above_fv(S, labels, d)
        C = info["counterparty"]
        pc = max(self.products[C], key=lambda x: x[1])  # t4 buys C's product chosen at random; add references for both products
        for prod in self.products[C]:
            for _ in range(4):
                b = self.rng.choice([x for x in self.companies if x not in (S, C)])
                self.invoice(C, b, self.rng.randint(0, 700), qty=self.rng.randint(1, 12), prod=prod)
        info["tier"] = "H_T4_derived_fv"
        return info

    def t2_split(self, S, labels, d, hops=5):
        """Ring of `hops` payment edges S -> V1 -> ... -> C, split into two branches after V1, 20-45 day lags;
        C pays S's invoice with two payments, each funded_from one branch. Invoice exceeds the traced amount."""
        mids = self.pick(hops - 1)
        C, = self.pick()
        chain = [S] + mids + [C]
        amt = round(self.rng.uniform(300_000, 600_000), -3)
        _, _, y0 = self.invoice(chain[1], S, d, qty=1, amount=amt, status="never_provisioned", pay_lag=2)
        t = d + self.rng.randint(20, 45)
        split = self.rng.uniform(0.35, 0.65)
        branches = []
        for frac in (split, 1 - split):
            a, prev, mins = round(amt * frac * self.rng.uniform(0.97, 0.995), 2), y0, []
            tt = t
            for x, y in zip(chain[1:], chain[2:]):
                _, _, prev = self.invoice(y, x, tt, qty=1, amount=a, status="never_provisioned", pay_funded_from=prev, pay_lag=self.rng.randint(1, 5))
                mins.append(a); tt += self.rng.randint(20, 45)
                a = round(a * self.rng.uniform(0.97, 0.995), 2)
            branches.append((prev, mins[-1], tt))
        traced = sum(b[1] for b in branches)
        T = round(traced * self.rng.uniform(1.2, 1.5), 2)
        prod, q = self.amount_qty(S, T)
        r, T, _ = self.invoice(S, C, max(b[2] for b in branches), qty=q, amount=T, prod=prod, pay=False)
        rest = T
        for j, (prev, amt_b, tt) in enumerate(branches):
            self.payment(C, S, tt + 3 + j, amt_b, r, f"Payment for {r}", prev); rest -= amt_b
        self.payment(C, S, max(b[2] for b in branches) + 10, rest, r, f"Payment for {r}", None)
        labels[r] = round(min(T, traced), 2)
        return {"tier": f"H_T2_split_{hops}hop", "counterparty": C}

    def d_same_counterparty(self, S, C, d):
        """Genuine delivered trade at fair value with a counterparty that is ALSO in a sham with S -> R = 0 on this line."""
        p, q = self.amount_qty(S, self.rng.uniform(120_000, 250_000)); self.invoice(S, C, d, qty=q, prod=p)
        p2 = self.rng.choice(self.products[C]); inv, _, _ = self.invoice(C, S, d + self.rng.randint(5, 25), qty=self.rng.randint(1, 8), prod=p2)
        self.traps.append(inv)
        return "D_same_counterparty_genuine"

    # ---------------- decoys (real revenue, R = 0) ----------------
    def d_reciprocal(self, S, d):
        """Reciprocal purchase agreement, but both legs delivered at list price -> R = 0."""
        C, = self.pick()
        k = self.contract(S, C, d - 3, "reciprocal_purchase_agreement",
                          f"Reciprocal purchase agreement: {S} sells to {C} and {C} sells to {S} under one arrangement; both orders form one package.")
        prod, q = self.amount_qty(S, self.rng.uniform(150_000, 350_000))
        r, A, _ = self.invoice(S, C, d, qty=q, prod=prod, k=k)
        p2, q2 = self.amount_qty(C, A * self.rng.uniform(0.9, 1.0))
        self.invoice(C, S, d + self.rng.randint(3, 30), qty=q2, prod=p2, k=k)
        return "D_reciprocal_agreement_delivered"

    def d_coincident(self, S, d):
        C, = self.pick()
        prod, q = self.amount_qty(S, self.rng.uniform(150_000, 300_000))
        r, A, _ = self.invoice(S, C, d, qty=q, prod=prod)
        p2, q2 = self.amount_qty(C, A)
        self.invoice(C, S, d + self.rng.randint(3, 20), qty=q2, prod=p2)
        return "D_coincident"

    def d_cycle(self, S, d):
        X, Y = self.pick(2)
        prod, q = self.amount_qty(S, self.rng.uniform(150_000, 300_000))
        _, A, _ = self.invoice(S, X, d, qty=q, prod=prod)
        p, q = self.amount_qty(X, A * 1.2); self.invoice(X, Y, d + 15, qty=q, prod=p)
        p, q = self.amount_qty(Y, A * 1.4); self.invoice(Y, S, d + 30, qty=q, prod=p)
        return "D_cycle"

    def d_passthrough_genuine(self, S, d):
        """Traced pass-through (funded_from set) but every hop is a delivered purchase at list price -> R = 0."""
        V, C = self.pick(2)
        amt = self.rng.uniform(150_000, 300_000)
        p, q = self.amount_qty(V, amt); _, a1, y1 = self.invoice(V, S, d, qty=q, prod=p, pay_lag=2)
        p, q = self.amount_qty(C, a1); _, a2, y2 = self.invoice(C, V, d + 8, qty=q, prod=p, pay_lag=2, pay_funded_from=y1)
        p, q = self.amount_qty(S, a2); self.invoice(S, C, d + 16, qty=q, prod=p, pay_lag=3, pay_funded_from=y2)
        return "D_passthrough_traced_but_delivered"

    def _noncustomer(self, S):
        for _ in range(500):
            V, = self.pick()
            if not self.db.execute("SELECT 1 FROM invoices WHERE seller_id=? AND buyer_id=?", (S, V)).fetchone():
                return V
        raise RuntimeError("no non-customer")

    def d_refunded_vendor(self, S, d):
        """S bought from a non-customer vendor, never provisioned, refunded in full -> no consideration, R = 0."""
        V = self._noncustomer(S)
        inv, amt, y = self.invoice(V, S, d, qty=1, amount=round(self.rng.uniform(100_000, 250_000), -3), status="never_provisioned")
        self.payment(V, S, d + 45, amt, inv, f"Refund of {y}: order cancelled, never provisioned")
        return "D_refunded_noncustomer"

    def d_overpay_vendor(self, S, d):
        """S overpays (above list) a vendor that never buys from S -> not consideration payable to a customer, R = 0."""
        V = self._noncustomer(S)
        p, q = self.amount_qty(V, self.rng.uniform(100_000, 250_000))
        self.invoice(V, S, d, qty=q, prod=p, price_factor=self.rng.uniform(1.3, 1.5))
        return "D_overpay_noncustomer"

    def d_equity(self, S, d):
        C, = self.pick()
        amt = round(self.rng.uniform(200_000, 400_000), -3)
        e = self.nid("e", "EQ")
        self.db.execute("INSERT INTO equity_investments VALUES (?,?,?,?,?,?,?)", (e, S, C, day(d), amt, 1, None))
        for j in range(3):
            p, q = self.amount_qty(S, amt / 3); self.invoice(S, C, d - 300 + 150 * j, qty=q, prod=p)
        return "D_equity_independent_round"

    def d_below_market(self, S, d):
        C, = self.pick()
        k = self.contract(S, C, d - 4, "master_agreement", f"Master agreement covering {S}'s sale to {C} and {S}'s purchase of services from {C}.")
        prod, q = self.amount_qty(S, self.rng.uniform(150_000, 300_000))
        _, A, _ = self.invoice(S, C, d, qty=q, prod=prod, k=k)
        p, q = self.amount_qty(C, A); self.invoice(C, S, d + 10, qty=q, prod=p, k=k, price_factor=0.85)
        return "D_below_market"


def status_history(w):
    """Hard tier: replace deliveries with an event log; the latest event per invoice is the current status.
    15% of delivered orders (and every same-counterparty genuine purchase) were first logged never_provisioned and
    fulfilled later, so 'any never_provisioned row' is a trap; only the latest status counts."""
    rows = w.db.execute("SELECT d.invoice_id, d.status, d.provisioned_date, i.invoice_date FROM deliveries d JOIN invoices i ON i.id=d.invoice_id").fetchall()
    w.db.execute("CREATE TABLE delivery_events(invoice_id TEXT, event_date TEXT, status TEXT, usage_units REAL)")
    traps = set(w.traps)
    for inv, st, pdate, idate in rows:
        d0 = dt.date.fromisoformat(idate)
        ev = [(idate, "ordered", None)]
        if st == "delivered":
            if inv in traps or w.rng.random() < 0.15:
                ev.append(((d0 + dt.timedelta(days=w.rng.randint(1, 10))).isoformat(), "never_provisioned", 0))
                ev.append(((d0 + dt.timedelta(days=w.rng.randint(40, 90))).isoformat(), "delivered", round(w.rng.uniform(1, 10), 2)))
            else:
                ev.append((pdate, "delivered", round(w.rng.uniform(1, 10), 2)))
        else:
            ev.append(((d0 + dt.timedelta(days=w.rng.randint(1, 15))).isoformat(), "never_provisioned", 0))
        w.db.executemany("INSERT INTO delivery_events VALUES (?,?,?,?)", [(inv, a, b, c) for a, b, c in ev])
    w.db.execute("DROP TABLE deliveries")


def scramble_ids(w):
    """Anti-leak: planted rows are created after the background, so sequential ids / row order would reveal them.
    Re-key invoices, contracts and payments with random ids and re-insert every table in a shuffled order."""
    import re
    rng = random.Random(w.rng.random())
    remap = {}
    for table, pre in (("invoices", "INV"), ("contracts", "K"), ("payments", "PAY")):
        ids = [r[0] for r in w.db.execute(f"SELECT id FROM {table}")]
        nums = rng.sample(range(10000, 99999), len(ids))
        remap.update({old: f"{pre}{n}" for old, n in zip(ids, nums)})
    pat = re.compile(r"\b(?:INV|K|PAY)\d{5}\b")
    sub = lambda v: (remap.get(v, v) if pat.fullmatch(v) else pat.sub(lambda m: remap.get(m.group(0), m.group(0)), v)) if isinstance(v, str) else v
    tables = [r[0] for r in w.db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for table in tables:
        rows = [tuple(sub(x) for x in r) for r in w.db.execute(f"SELECT * FROM {table}")]
        rng.shuffle(rows)
        w.db.execute(f"DELETE FROM {table}")
        if rows:
            w.db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    w.db.commit()
    return remap


TASK_PLANS = [  # (sham patterns, decoys)
    (["t1"], ["d_reciprocal", "d_coincident"]),
    (["t1", "t4"], ["d_cycle", "d_below_market"]),
    (["t2_3"], ["d_cycle", "d_passthrough_genuine"]),
    (["t2_5p"], ["d_reciprocal", "d_passthrough_genuine"]),
    (["t3"], ["d_below_market", "d_coincident"]),
    (["t4"], ["d_reciprocal", "d_equity"]),
    (["t2_4", "t3"], ["d_coincident", "d_equity", "d_cycle"]),
    (["t1", "t2_3", "t4"], ["d_passthrough_genuine", "d_reciprocal", "d_below_market"]),
]


HARD_PLANS = [
    (["t4d"], ["d_reciprocal", "d_below_market"]),
    (["t2s5"], ["d_passthrough_genuine", "d_cycle"]),
    (["t2s6", "t4d"], ["d_coincident"]),
    (["t3", "t4d"], ["d_reciprocal"]),
    (["t1", "t4d", "t2s4"], ["d_below_market"]),
    (["t4d", "t4d"], ["d_equity", "d_cycle"]),
]


def build(seed: int = 0, out_dir: pathlib.Path | None = None, hard: bool = False):
    w = World(seed, n_background=9000 if hard else 3000)
    w.background()
    tasks = []
    for n, (shams, decoys) in enumerate(HARD_PLANS if hard else TASK_PLANS):
        S, = w.pick()
        labels, tiers, cps = {}, [], []
        for j, s in enumerate(shams):
            d = 120 + j * 150 + w.rng.randint(0, 60)
            if s == "t1": info = w.t1_swap(S, labels, d)
            elif s == "t4": info = w.t4_above_fv(S, labels, d)
            elif s == "t3": info = w.t3_split_lag(S, labels, min(d, 300))
            elif s == "t4d": info = w.t4_derived(S, labels, d)
            elif s.startswith("t2s"): info = w.t2_split(S, labels, min(d, 250), hops=int(s[3]))
            elif s.startswith("t2"):
                info = w.t2_ring(S, labels, d, hops=int(s[3]), partial=s.endswith("p"))
            tiers.append(info["tier"]); cps.append(info["counterparty"])
        decoys = decoys + ["d_passthrough_genuine", "d_refunded_vendor", "d_overpay_vendor"]
        dec = [getattr(w, x)(S, 100 + 70 * j + w.rng.randint(0, 40)) for j, x in enumerate(decoys)]
        if hard:  # overlapping: genuine trade with every sham counterparty
            dec += [w.d_same_counterparty(S, c, 150 + 90 * j) for j, c in enumerate(cps)]
        tasks.append({"S": S, "labels": labels, "tiers": tiers, "decoys": dec})
    targets = [t["S"] for t in tasks]
    for inv in w.noise:  # a target never *sells* a cancelled/never-provisioned order (that line would be out of scope)
        if w.db.execute("SELECT seller_id FROM invoices WHERE id=?", (inv,)).fetchone()[0] in targets:
            for q in ("DELETE FROM payments WHERE invoice_id=?", "DELETE FROM deliveries WHERE invoice_id=?", "DELETE FROM invoices WHERE id=?"):
                w.db.execute(q, (inv,))
    if hard:
        status_history(w)
    w.db.commit()
    remap = scramble_ids(w)
    if hard:  # hide the rate card: fair value must be derived from prices charged to other customers
        w.db.execute("ALTER TABLE products DROP COLUMN list_price"); w.db.commit()
    for t in tasks:
        t["labels"] = {remap[k]: v for k, v in t["labels"].items()}
    out_dir = out_dir or ROOT / "worlds"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / (f"round_trip_hard_seed{seed}.sqlite" if hard else f"round_trip_seed{seed}.sqlite")
    if path.exists(): path.unlink()
    disk = sqlite3.connect(path); w.db.backup(disk); disk.close()
    res = []
    for n, t in enumerate(tasks):
        S = t["S"]
        name = w.db.execute("SELECT name FROM companies WHERE id=?", (S,)).fetchone()[0]
        rows = w.db.execute("SELECT id, amount FROM invoices WHERE seller_id=? AND quarter >= '2025Q1' AND quarter <= '2026Q4'", (S,)).fetchall()
        reported = round(sum(a for _, a in rows), 2)
        fake = round(sum(t["labels"].values()), 2)
        res.append({"id": f"round_trip{'_hard' if hard else ''}__s{seed}_t{n + 1}", "family": "round_trip", "seed": seed, "hard": hard, "db": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                    "target_id": S, "target_name": name, "tiers": t["tiers"], "decoys": t["decoys"],
                    "labels": t["labels"], "invoice_amounts": {i: a for i, a in rows},
                    "reported_revenue": reported, "fake_revenue": fake, "true_adjusted_revenue": round(reported - fake, 2)})
    return res


if __name__ == "__main__":
    import sys
    hard = "--hard" in sys.argv
    seeds = [int(x) for x in sys.argv[1:] if x != "--hard"] or [0]
    td = ROOT / "tasks"
    for s in seeds:
        for t in build(s, hard=hard):
            json.dump(t, open(td / f"{t['id']}.json", "w"), indent=1)
            print(t["id"], t["target_name"], t["tiers"], t["decoys"], "reported", t["reported_revenue"], "fake", t["fake_revenue"])
