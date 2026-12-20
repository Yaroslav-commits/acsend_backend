"""
Боевой движок «Ки-Клэш» v2.

Каждый ход оба игрока ВСЛЕПУЮ и одновременно выбирают действие:
  strike    Удар        бьёт заряжающихся (x1.4); блок его контрит
  guard     Блок        гасит удар и контратакует; залп его пробивает
  charge    Заряд       +3 ки, но ты открыт
  blast     Залп        2 ки, x1.6, ломает блок; залп vs залп → КЛЭШ ЛУЧЕЙ
  ult       Ульта       5 ки, уникальный приём бойца: не блокируется, перебивает залп;
                        ульта vs ульта → МЕГА-КЛЭШ
  transform Форма       тратит ки, следующая форма прямо в бою (ты открыт)
  swap      Смена       выпустить бойца из запаса (ты открыт)

Сверху:
  Прочтение   угадал действие → комбо до x3 (+15% урона за стак)
  Ярость      копится от урона и прочтений; 100 → ПРОБУЖДЕНИЕ: +30% урона, +1 ки/ход, 3 хода
  Статусы     поджог, оглушение, заморозка, щит, слом брони
  События     каждые 5 ходов арена меняет правила на 2 хода
  Чутьё       ИИ выдаёт намерения подсказкой (иногда обманной)
  Криты       8% базово, x1.5
"""
import random
import time
import uuid

from . import content as C

KI_MAX = 10
KI_START = 3
TURN_LIMIT = 30
CHOOSE_TIMEOUT = 25
CLASH_TIMEOUT = 12
MAX_TAPS = 60
LIMIT_MAX = 100
ACTIONS = ("strike", "guard", "charge", "blast", "ult", "transform", "swap", "wait")


# ═════════════════════ Бойцы ═════════════════════
def make_fighter(cid, max_form=0, level=1, form=0, oc=None, hpx=1.0):
    data = C.oc_character(oc) if cid == "oc" else C.CHARACTERS[cid]
    max_form = max(0, min(max_form, len(data["forms"]) - 1))
    f = {
        "cid": cid, "name": data["name"], "title": data["title"], "rarity": data["rarity"],
        "element": data["element"], "color": data["color"],
        "forms": [dict(x) for x in data["forms"]],
        "base": {"hp": round(data["hp"] * hpx), "atk": data["atk"], "df": data["df"]},
        "level": level, "form": min(form, max_form), "max_form": max_form, "ko": False,
        "hp": 0, "max_hp": 1, "look": data.get("look"),
        "ult": dict(data["ult"]), "passive": dict(data["passive"]), "quotes": data.get("quotes", {}),
        "st": {},
    }
    recalc(f, full=True)
    return f


def recalc(f, full=False):
    mult = f["forms"][f["form"]]["mult"]
    lv = 1 + 0.08 * (f["level"] - 1)
    old_max = f["max_hp"]
    f["atk"] = round(f["base"]["atk"] * mult * lv)
    f["df"] = round(f["base"]["df"] * mult * lv)
    f["max_hp"] = round(f["base"]["hp"] * lv * (1 + (mult - 1) * 0.5))
    f["hp"] = f["max_hp"] if full else round(f["hp"] / old_max * f["max_hp"])
    f["power"] = int(f["atk"] * 80 + f["df"] * 40 + f["max_hp"] * 5)


def active(side):
    return side["team"][side["active"]]


def pk(f):
    return f["passive"]["kind"]


def _stats():
    return {"dmg": 0, "reads": 0, "max_combo": 0, "clash_wins": 0, "ults": 0, "crits": 0, "transforms": 0}


# ═════════════════════ Создание боя ═════════════════════
def new_battle(mode, sides, stage=None):
    now = time.time()
    b = {
        "id": uuid.uuid4().hex[:12], "mode": mode, "stage": stage, "created": now,
        "sides": [dict(s, active=0, ki=KI_START, combo=0, limit=0, stats=_stats()) for s in sides],
        "turn": 1, "phase": "choose", "pending": {}, "clash": {},
        "deadline": now + CHOOSE_TIMEOUT, "winner": None, "last": None, "clash_info": None,
        "hist": [[], []], "cur": None, "settled": False, "rewards": {},
        "event": None, "plan": {}, "tells": {},
    }
    _start_turn(b, [])
    return b


# ═════════════════════ Легальность ═════════════════════
def stunned(f):
    return f["st"].get("stun", 0) > 0


def legal_actions(b, i):
    s = b["sides"][i]
    f = active(s)
    if stunned(f):
        return {"wait": True}
    nxt = f["forms"][f["form"] + 1] if f["form"] < f["max_form"] else None
    return {
        "strike": True, "guard": True,
        "charge": s["ki"] < KI_MAX and not f["st"].get("freeze"),
        "blast": s["ki"] >= C.BLAST_COST,
        "ult": s["ki"] >= C.ULT_COST,
        "transform": bool(nxt) and s["ki"] >= nxt["cost"],
        "swap": any(not x["ko"] and k != s["active"] for k, x in enumerate(s["team"])),
    }


def sanitize(b, i, a):
    legal = legal_actions(b, i)
    if legal.get("wait"):
        return {"type": "wait"}
    if not isinstance(a, dict) or a.get("type") not in ACTIONS or not legal.get(a["type"]):
        return {"type": "guard"}
    if a["type"] == "swap":
        s = b["sides"][i]
        to = a.get("to")
        if not isinstance(to, int) or not (0 <= to < len(s["team"])) or to == s["active"] or s["team"][to]["ko"]:
            to = next(k for k, x in enumerate(s["team"]) if not x["ko"] and k != s["active"])
        return {"type": "swap", "to": to}
    return {"type": a["type"]}


def category(t):
    return t if t in ("strike", "blast", "guard", "ult") else "open"


# ═════════════════════ Урон ═════════════════════
def calc(b, att, dfn, mult, kind, ignore_def=False):
    sa, sd = b["sides"][att], b["sides"][dfn]
    a, d = active(sa), active(sd)
    ev = (b["event"] or {}).get("id")
    m = mult
    if kind == "strike" and pk(a) == "strike_plus":
        m *= 1.2
    if kind in ("blast", "ult", "clash") and pk(a) == "beam_plus":
        m *= 1.15
    if ev == "eclipse" and kind in ("blast", "ult", "clash"):
        m *= 1.4
    if ev == "heavy" and kind in ("strike", "counter"):
        m *= 1.3
    if pk(a) == "lowhp_dmg" and a["hp"] / a["max_hp"] < 0.3:
        m *= 1.25
    if a["st"].get("awake"):
        m *= 1.3
    m *= 1 + (0.2 if pk(a) == "combo_plus" else 0.15) * sa["combo"]
    if pk(d) == "beam_resist" and kind in ("blast", "ult", "clash"):
        m *= 0.88
    crit = False
    if kind in ("strike", "blast", "counter", "ult"):
        cc = 0.08 + (0.17 if pk(a) == "crit" else 0) + (0.2 if ev == "chaos" else 0)
        if kind == "ult" and a["ult"]["fx"] != "multi":
            cc = 0
        if random.random() < cc:
            crit = True
            m *= 1.5
    dfv = 0 if ignore_def else d["df"] * (0.7 if d["st"].get("armor") else 1)
    dmg = a["atk"] * m * random.uniform(0.92, 1.08) * 100 / (100 + dfv) * 1.6
    return max(1, int(dmg)), crit


# ═════════════════════ Ход ═════════════════════
def submit(b, i, action):
    if b["phase"] != "choose" or i in b["pending"]:
        return False
    b["pending"][i] = action
    _ai_fill(b)
    if len(b["pending"]) == 2:
        resolve_turn(b)
    return True


def submit_clash(b, i, taps):
    if b["phase"] != "clash" or i in b["clash"]:
        return False
    try:
        taps = int(taps)
    except (TypeError, ValueError):
        taps = 0
    b["clash"][i] = max(0, min(MAX_TAPS, taps))
    _ai_fill(b)
    if len(b["clash"]) == 2:
        resolve_clash(b)
    return True


def tick(b):
    if time.time() < b["deadline"]:
        return
    if b["phase"] == "choose":
        for i in (0, 1):
            b["pending"].setdefault(i, {"type": "guard"})
        resolve_turn(b)
    elif b["phase"] == "clash":
        for i in (0, 1):
            b["clash"].setdefault(i, 0)
        resolve_clash(b)


def surrender(b, i):
    if b["phase"] == "over":
        return
    b["phase"] = "over"
    b["winner"] = 1 - i
    b["last"] = {"turn": b["turn"], "acts": [None, None], "events": [{"t": "surrender", "side": i}],
                 "log": [f'{b["sides"][i]["name"]} сдаётся.']}


def _ai_fill(b):
    for i in (0, 1):
        s = b["sides"][i]
        if not s.get("ai"):
            continue
        if b["phase"] == "choose" and i not in b["pending"]:
            b["pending"][i] = b["plan"].get(i) or ai_choose(b, i)
        if b["phase"] == "clash" and i not in b["clash"]:
            b["clash"][i] = int(random.uniform(14, 24) + s.get("diff", 2) * 2.6)


def _quote(f, key, side, ev):
    q = f.get("quotes", {}).get(key)
    if q:
        ev.append({"t": "quote", "side": side, "text": q, "name": f["name"]})


def resolve_turn(b):
    acts = [sanitize(b, i, b["pending"].get(i)) for i in (0, 1)]
    ev, log = [], []
    for i in (0, 1):
        b["hist"][i].append(acts[i]["type"])
        ev.append({"t": "act", "side": i, "a": acts[i]["type"]})

    for i in (0, 1):
        s = b["sides"][i]
        a = acts[i]
        f = active(s)
        t = a["type"]
        if t == "wait":
            ev.append({"t": "stunned", "side": i})
            log.append(f'💫 {f["name"]} оглушён и пропускает ход.')
        elif t == "swap":
            s["active"] = a["to"]
            ev.append({"t": "swap", "side": i, "to": a["to"]})
            log.append(f'{s["name"]}: на арену выходит {active(s)["name"]}!')
        elif t == "blast":
            s["ki"] -= C.BLAST_COST
        elif t == "ult":
            s["ki"] -= C.ULT_COST
            s["stats"]["ults"] += 1
            ev.append({"t": "ult", "side": i, "name": f["ult"]["name"], "cid": f["cid"]})
            _quote(f, "ult", i, ev)
        elif t == "charge":
            gain = 4 if pk(f) == "charge_plus" else 3
            if (b["event"] or {}).get("id") == "heavy":
                gain -= 1
            s["ki"] = min(KI_MAX, s["ki"] + gain)
            ev.append({"t": "charge", "side": i, "gain": gain})
        elif t == "transform":
            s["ki"] -= f["forms"][f["form"] + 1]["cost"]
            f["form"] += 1
            recalc(f)
            f["hp"] = min(f["max_hp"], f["hp"] + round(f["max_hp"] * 0.1))
            s["stats"]["transforms"] += 1
            ev.append({"t": "transform", "side": i, "form": f["form"], "name": f["forms"][f["form"]]["name"]})
            _quote(f, "transform", i, ev)
            log.append(f'⚡ {f["name"]}: {f["forms"][f["form"]]["name"]}!')

    b["cur"] = {"acts": acts, "ev": ev, "log": log}
    types = [a["type"] for a in acts]

    if types in (["blast", "blast"], ["ult", "ult"]):
        mega = types[0] == "ult"
        b["phase"] = "clash"
        b["clash"] = {}
        b["clash_info"] = {"turn": b["turn"], "mega": mega,
                           "colors": [active(s)["color"] for s in b["sides"]],
                           "names": [active(s)["name"] for s in b["sides"]]}
        b["deadline"] = time.time() + CLASH_TIMEOUT
        b["pending"] = {}
        _ai_fill(b)
        if len(b["clash"]) == 2:
            resolve_clash(b)
        return

    cats = [category(t) for t in types]
    hits, reads, effects = [], [], []

    def H(i, j, mult, kind, **kw):
        hits.append(dict(frm=i, to=j, mult=mult, kind=kind, **kw))

    def ult_hits(i, j, k):
        f = active(b["sides"][i])
        u = f["ult"]
        if u["fx"] == "multi":
            for _ in range(u.get("hits", 5)):
                H(i, j, u["mult"] * k, "ult")
        elif u["fx"] == "execute":
            H(i, j, (u["mult"] + u.get("bonus", 1.0) * (1 - f["hp"] / f["max_hp"])) * k, "ult")
        else:
            H(i, j, u["mult"] * k, "ult", ignore_def=u["fx"] == "pierce")
        effects.append((i, j, u))

    for i in (0, 1):
        j = 1 - i
        ci, cj = cats[i], cats[j]
        if ci == "strike":
            if cj == "guard":
                plus = pk(active(b["sides"][j])) == "counter_plus"
                ev.append({"t": "guard", "side": j})
                H(j, i, 1.0 if plus else 0.6, "counter")
                if plus:
                    b["sides"][j]["ki"] = min(KI_MAX, b["sides"][j]["ki"] + 1)
                reads.append(j)
            elif cj == "open":
                H(i, j, 1.4, "strike")
                reads.append(i)
            else:
                H(i, j, 1.0, "strike")
        elif ci == "blast":
            if cj == "guard":
                ev.append({"t": "guardbreak", "side": j})
                H(i, j, 0.8, "blast")
                reads.append(i)
            elif cj == "open":
                H(i, j, 1.6 * 1.4, "blast")
                reads.append(i)
            elif cj == "strike":
                H(i, j, 1.6, "blast")
            elif cj == "ult":
                ev.append({"t": "overpower", "side": j})
        elif ci == "ult":
            if cj == "open":
                ult_hits(i, j, 1.2)
                reads.append(i)
            elif cj == "guard":
                ev.append({"t": "guardbreak", "side": j})
                ult_hits(i, j, 1.0)
                reads.append(i)
            elif cj == "blast":
                ult_hits(i, j, 0.75)
            else:
                ult_hits(i, j, 1.0)
    if cats == ["guard", "guard"]:
        for s in b["sides"]:
            s["ki"] = min(KI_MAX, s["ki"] + 1)
        ev.append({"t": "standoff"})
        log.append("Противостояние взглядов. Оба копят ки.")
    _finish(b, hits, reads, effects)


def resolve_clash(b):
    info = b["clash_info"]
    t = [b["clash"].get(0, 0), b["clash"].get(1, 0)]
    score = [t[i] * (active(b["sides"][i])["atk"] ** 0.5) * random.uniform(0.95, 1.05) for i in (0, 1)]
    w = 0 if score[0] >= score[1] else 1
    l = 1 - w
    b["sides"][w]["stats"]["clash_wins"] += 1
    cur = b["cur"]
    cur["ev"].append({"t": "clash", "winner": w, "taps": t, "mega": info["mega"]})
    cur["log"].append(f'☄️ {"МЕГА-" if info["mega"] else ""}КЛЭШ! {b["sides"][w]["name"]} продавливает луч ({t[w]} против {t[l]})!')
    hits = [dict(frm=w, to=l, mult=3.2 if info["mega"] else 2.2, kind="clash")]
    effects = []
    if info["mega"]:
        u = active(b["sides"][w])["ult"]
        if u["fx"] != "multi":
            effects.append((w, l, u))
    b["phase"] = "choose"
    _finish(b, hits, [w], effects)


# ═════════════════════ Завершение хода ═════════════════════
def _heal(b, i, f, amount, ev):
    amount = int(min(amount, f["max_hp"] - f["hp"]))
    if amount > 0 and not f["ko"]:
        f["hp"] += amount
        ev.append({"t": "heal", "side": i, "amount": amount, "idx": b["sides"][i]["team"].index(f)})


def _rage(b, i, amount):
    s = b["sides"][i]
    if pk(active(s)) == "rage":
        amount *= 1.5
    s["limit"] = min(LIMIT_MAX, s["limit"] + amount)


def _finish(b, hits, reads, effects):
    cur = b["cur"]
    ev, log = cur["ev"], cur["log"]
    fresh = set()

    for r in reads:
        sr, sv = b["sides"][r], b["sides"][1 - r]
        sr["combo"] = min(3, sr["combo"] + 1)
        sv["combo"] = 0
        sr["stats"]["reads"] += 1
        sr["stats"]["max_combo"] = max(sr["stats"]["max_combo"], sr["combo"])
        if pk(active(sr)) == "read_ki":
            sr["ki"] = min(KI_MAX, sr["ki"] + 1)
        _rage(b, 1 - r, 10)
        ev.append({"t": "read", "side": r, "combo": sr["combo"]})

    dealt = [0, 0]
    got_hit = [False, False]
    for h in hits:
        i, j = h["frm"], h["to"]
        tgt = active(b["sides"][j])
        if tgt["ko"]:
            continue
        if h["kind"] == "strike" and pk(tgt) == "dodge" and random.random() < 0.2:
            ev.append({"t": "dodge", "side": j})
            log.append(f'💨 {tgt["name"]} уворачивается!')
            continue
        amt, crit = calc(b, i, j, h["mult"], h["kind"], h.get("ignore_def", False))
        absorbed = min(tgt["st"].get("shield", 0), amt)
        if absorbed:
            tgt["st"]["shield"] -= absorbed
            amt -= absorbed
            if tgt["st"]["shield"] <= 0:
                tgt["st"].pop("shield", None)
                tgt["st"].pop("shield_t", None)
        tgt["hp"] = max(0, tgt["hp"] - amt)
        dealt[i] += amt
        b["sides"][i]["stats"]["dmg"] += amt
        if crit:
            b["sides"][i]["stats"]["crits"] += 1
        ev.append({"t": "hit", "from": i, "to": j, "kind": h["kind"], "amount": amt, "crit": crit,
                   "absorbed": absorbed})
        _rage(b, j, amt / tgt["max_hp"] * 75)
        got_hit[j] = True
        att = active(b["sides"][i])
        if pk(att) == "lifesteal" and amt:
            _heal(b, i, att, amt * 0.08, ev)

    for j in (0, 1):
        if got_hit[j]:
            b["sides"][j]["ki"] = min(KI_MAX, b["sides"][j]["ki"] + 1)

    # эффекты ульт
    for i, j, u in effects:
        sa, sd = b["sides"][i], b["sides"][j]
        att, tgt = active(sa), active(sd)
        fx = u["fx"]
        if fx == "burn" and not tgt["ko"]:
            tgt["st"]["burn"] = u.get("turns", 3)
            fresh.add((j, "burn"))
            ev.append({"t": "status", "side": j, "s": "burn"})
        elif fx == "stun" and not tgt["ko"]:
            tgt["st"]["stun"] = u.get("turns", 1)
            fresh.add((j, "stun"))
            ev.append({"t": "status", "side": j, "s": "stun"})
        elif fx == "freeze" and not tgt["ko"]:
            tgt["st"]["freeze"] = u.get("turns", 2)
            fresh.add((j, "freeze"))
            sd["ki"] = max(0, sd["ki"] - u.get("drain", 3))
            ev.append({"t": "status", "side": j, "s": "freeze"})
        elif fx == "pierce":
            sd["ki"] = max(0, sd["ki"] - u.get("drain", 3))
            ev.append({"t": "drain", "side": j, "amount": u.get("drain", 3)})
        elif fx == "absorb":
            _heal(b, i, att, dealt[i] * u.get("heal", 0.5), ev)
            st = min(sd["ki"], u.get("steal", 2))
            sd["ki"] -= st
            sa["ki"] = min(KI_MAX, sa["ki"] + st)
            ev.append({"t": "drain", "side": j, "amount": st})
        elif fx == "team_heal":
            for f in sa["team"]:
                _heal(b, i, f, f["max_hp"] * u.get("heal", 0.2), ev)
        elif fx == "shield":
            att["st"]["shield"] = int(att["max_hp"] * u.get("shield", 0.35))
            att["st"]["shield_t"] = u.get("turns", 2)
            fresh.add((i, "shield_t"))
            ev.append({"t": "status", "side": i, "s": "shield"})
        elif fx == "combo":
            sa["combo"] = min(3, sa["combo"] + u.get("combo", 2))
            sa["stats"]["max_combo"] = max(sa["stats"]["max_combo"], sa["combo"])
            ev.append({"t": "read", "side": i, "combo": sa["combo"]})
        elif fx == "tide":
            sa["ki"] = min(KI_MAX, sa["ki"] + u.get("ki", 4))
            ev.append({"t": "charge", "side": i, "gain": u.get("ki", 4)})
        elif fx == "crush" and not tgt["ko"]:
            tgt["st"]["armor"] = u.get("turns", 2)
            fresh.add((j, "armor"))
            ev.append({"t": "status", "side": j, "s": "armor"})

    # конец хода: поджог, регенерация, события
    event_id = (b["event"] or {}).get("id")
    for i in (0, 1):
        s = b["sides"][i]
        f = active(s)
        if f["ko"] or f["hp"] <= 0:
            continue
        if f["st"].get("burn") and (i, "burn") not in fresh:
            amt = max(1, int(f["max_hp"] * 0.06))
            f["hp"] = max(0, f["hp"] - amt)
            b["sides"][1 - i]["stats"]["dmg"] += amt
            ev.append({"t": "hit", "from": 1 - i, "to": i, "kind": "burn", "amount": amt, "crit": False, "absorbed": 0})
        if pk(f) == "regen":
            _heal(b, i, f, f["max_hp"] * 0.03, ev)
        if event_id == "sacred":
            _heal(b, i, f, f["max_hp"] * 0.05, ev)

    # нокауты
    alive = [True, True]
    for i in (0, 1):
        s = b["sides"][i]
        f = active(s)
        if f["hp"] <= 0 and not f["ko"]:
            f["ko"] = True
            f["st"] = {}
            ev.append({"t": "ko", "side": i, "name": f["name"]})
            _quote(f, "ko", i, ev)
            log.append(f'💀 {f["name"]} повержен!')
            s["limit"] = min(LIMIT_MAX, s["limit"] + 30)
            nxt = next((k for k, x in enumerate(s["team"]) if not x["ko"]), None)
            if nxt is None:
                alive[i] = False
            else:
                s["active"] = nxt
                s["combo"] = 0
                ev.append({"t": "swap", "side": i, "to": nxt, "forced": True})
                log.append(f'На арену выходит {active(s)["name"]}!')

    # длительности статусов
    for i in (0, 1):
        for f in b["sides"][i]["team"]:
            for key in ("burn", "stun", "freeze", "armor", "awake", "shield_t"):
                if f["st"].get(key) and (i, key) not in fresh and not (key == "awake" and f is not active(b["sides"][i])):
                    f["st"][key] -= 1
                    if f["st"][key] <= 0:
                        f["st"].pop(key, None)
                        if key == "shield_t":
                            f["st"].pop("shield", None)

    # пробуждение + пассивный ки
    for i in (0, 1):
        s = b["sides"][i]
        f = active(s)
        if alive[i] and s["limit"] >= LIMIT_MAX and not f["st"].get("awake"):
            s["limit"] = 0
            f["st"]["awake"] = 3
            ev.append({"t": "awaken", "side": i, "name": f["name"]})
            log.append(f'✴️ {f["name"]} ПРОБУЖДАЕТСЯ!')
        gain = 1 + (1 if f["st"].get("awake") else 0) + (1 if event_id == "storm" else 0)
        s["ki"] = min(KI_MAX, s["ki"] + gain)

    over = False
    if not all(alive):
        over = True
        b["winner"] = None if not any(alive) else (0 if alive[0] else 1)
    elif b["turn"] >= TURN_LIMIT:
        over = True
        ratio = [sum(f["hp"] / f["max_hp"] for f in s["team"]) / len(s["team"]) for s in b["sides"]]
        b["winner"] = 0 if ratio[0] > ratio[1] else 1 if ratio[1] > ratio[0] else None
        log.append("⏱ Время вышло! Победа по оставшемуся здоровью.")

    b["last"] = {"turn": b["turn"], "acts": [a["type"] for a in cur["acts"]], "events": ev, "log": log}
    b["clash_info"] = None
    b["pending"] = {}
    b["clash"] = {}
    b["cur"] = None
    if over:
        b["phase"] = "over"
        b["tells"] = {}
    else:
        b["turn"] += 1
        b["phase"] = "choose"
        b["deadline"] = time.time() + CHOOSE_TIMEOUT
        _start_turn(b, ev)


def _start_turn(b, ev):
    # события арены
    e = b["event"]
    if e:
        e["left"] -= 1
        if e["left"] <= 0:
            b["event"] = None
            ev.append({"t": "event_end"})
    if not b["event"] and b["turn"] >= 4 and (b["turn"] - 4) % 5 == 0:
        eid = random.choice(list(C.EVENTS))
        b["event"] = dict(C.EVENTS[eid], id=eid, left=2)
        ev.append({"t": "event", **b["event"]})
    # ИИ заранее решает, что сделает, и может «выдать» себя
    b["plan"], b["tells"] = {}, {}
    for i in (0, 1):
        s = b["sides"][i]
        if not s.get("ai"):
            continue
        plan = ai_choose(b, i)
        b["plan"][i] = plan
        cat = category(plan["type"])
        diff = s.get("diff", 2)
        if plan["type"] != "wait" and random.random() < 0.5:
            if random.random() < min(0.35, 0.07 * diff):
                cat = random.choice([c for c in C.TELLS if c != cat])
            b["tells"][i] = random.choice(C.TELLS[cat])


# ═════════════════════ ИИ ═════════════════════
COUNTER = {"strike": "guard", "charge": "strike", "transform": "strike", "swap": "strike",
           "guard": "blast", "blast": "ult", "ult": "strike", "wait": "charge"}


def ai_choose(b, i):
    legal = legal_actions(b, i)
    if legal.get("wait"):
        return {"type": "wait"}
    s, o = b["sides"][i], b["sides"][1 - i]
    f, of = active(s), active(o)
    diff = s.get("diff", 2)
    w = {"strike": 3.0, "guard": 2.2, "charge": 2.4, "blast": 0.0, "ult": 0.0, "transform": 0.0, "swap": 0.0}
    if legal["blast"]:
        w["blast"] = 2.6
    if legal["ult"]:
        w["ult"] = 3.5 + (2 if of["hp"] / of["max_hp"] < 0.35 else 0)
    if o["ki"] < C.BLAST_COST:
        w["guard"] += 1.0
    else:
        w["strike"] += 0.6
    if stunned(of):
        w = {k: 0.0 for k in w}
        w.update(charge=3.0, strike=4.0, ult=6.0 if legal["ult"] else 0.0)
    if s["ki"] <= 1:
        w["charge"] += 1.5
    if legal["transform"]:
        w["transform"] = 6.0 if f["hp"] / f["max_hp"] < 0.65 else 3.0
    if legal["swap"] and f["hp"] / f["max_hp"] < 0.2:
        w["swap"] = 1.2
    hist = b["hist"][1 - i][-6:]
    if hist and not stunned(of):
        fav = max(set(hist), key=hist.count)
        ctr = COUNTER.get(fav, "strike")
        if not legal.get(ctr):
            ctr = "charge" if legal["charge"] else "strike"
        w[ctr] += 2.0 * hist.count(fav) / len(hist) * diff
    choices = [k for k, v in w.items() if v > 0 and legal.get(k)]
    act = {"type": random.choices(choices, [w[k] for k in choices])[0]}
    if act["type"] == "swap":
        act["to"] = max((k for k, x in enumerate(s["team"]) if not x["ko"] and k != s["active"]),
                        key=lambda k: s["team"][k]["hp"])
    return act


# ═════════════════════ Вид для клиента ═════════════════════
def view(b, me):
    opp = 1 - me
    return {
        "id": b["id"], "mode": b["mode"], "stage": b["stage"], "me": me,
        "phase": b["phase"], "turn": b["turn"], "turn_limit": TURN_LIMIT,
        "sides": [{"name": s["name"], "ki": s["ki"], "combo": s["combo"], "limit": round(s["limit"]),
                   "active": s["active"], "ai": bool(s.get("ai")), "team": s["team"], "stats": s["stats"]}
                  for s in b["sides"]],
        "legal": legal_actions(b, me) if b["phase"] == "choose" else {},
        "pending_me": me in b["pending"], "pending_opp": opp in b["pending"],
        "clash_me": me in b["clash"], "clash_info": b["clash_info"],
        "last": b["last"], "winner": b["winner"], "event": b["event"],
        "tell": b["tells"].get(opp),
        "deadline_in": max(0, round(b["deadline"] - time.time(), 1)),
        "rewards": b["rewards"].get(me),
        "costs": {"blast": C.BLAST_COST, "ult": C.ULT_COST, "ki_max": KI_MAX, "limit_max": LIMIT_MAX},
    }
