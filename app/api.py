"""
REST API для Mini App.

Связка фронта и бэка:
  Telegram ─(кнопка)→ сайт на GitHub Pages ─(fetch + X-Init-Data)→ этот API на bothost
  Каждый запрос несёт подписанный Telegram initData — сервер проверяет подпись токеном бота
  и так узнаёт, кто играет. Подделать чужой ID без токена бота нельзя.
"""
import random
import re
import time
from pathlib import Path

from aiohttp import web

from . import config, content as C, engine as E
from .auth import validate_init_data
from .db import DB, today

WEBAPP_DIR = Path(__file__).resolve().parent.parent / "webapp"
GHOST_WAIT = 15
STATIC_TYPES = {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".json",
                ".ico", ".woff", ".woff2", ".mp3", ".ogg", ".wav", ".txt"}


def build_app(db: DB, store) -> web.Application:
    routes = web.RouteTableDef()

    def err(msg, status=400):
        return web.json_response({"error": msg}, status=status)

    async def body(request):
        try:
            d = await request.json()
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    async def team_fighters(u):
        cards = await db.cards(u["id"])
        res = []
        for cid in u["team"] or []:
            if cid == "oc" and u["oc"]:
                res.append(E.make_fighter("oc", C.chapters_cleared(u["cleared"]), u["oc"].get("level", 1), oc=u["oc"]))
            elif cid in cards:
                res.append(E.make_fighter(cid, cards[cid]["max_form"], cards[cid]["level"]))
        return res

    async def profile(uid):
        u = await db.user(uid)
        cards = await db.cards(uid)
        m = db.missions_state(u)
        return {
            "user": {k: u[k] for k in ("id", "name", "crystals", "zeni", "rating", "wins", "losses",
                                       "cleared", "team", "oc")},
            "rank": await db.rank(u["rating"]),
            "daily_ready": u["last_daily"] != today(),
            "missions": [dict(x, progress=min(x["goal"], m["p"].get(x["stat"], 0)),
                              claimed=x["id"] in m["claimed"]) for x in C.MISSIONS],
            "cards": cards,
            "oc_card": C.oc_character(u["oc"]) if u["oc"] else None,
            "oc_max_form": C.chapters_cleared(u["cleared"]),
            "battle": await store.user_battle(uid),
        }

    def side_of(b, uid):
        for i, s in enumerate(b["sides"]):
            if s.get("uid") == uid and not s.get("ai"):
                return i
        return None

    async def settle(b):
        if b["phase"] != "over" or b["settled"]:
            return
        b["settled"] = True
        for i, s in enumerate(b["sides"]):
            if s.get("ai"):
                continue
            await store.clear_user_battle(s["uid"], b["id"])
            st = s["stats"]
            await db.track(s["uid"], {"wins": int(b["winner"] == i), "reads": st["reads"], "ults": st["ults"],
                                      "clash_wins": st["clash_wins"], "transforms": st["transforms"],
                                      "arena": int(b["mode"] != "pve")})

        if b["mode"] == "pve":
            uid = b["sides"][0]["uid"]
            u = await db.user(uid)
            stage = C.STAGES[b["stage"]]
            rw = {"win": b["winner"] == 0, "zeni": 0, "crystals": 0, "unlock": None, "card": None, "first": False}
            if b["winner"] == 0:
                if b["stage"] not in u["cleared"]:
                    rw["first"] = True
                    r = stage["reward"]
                    rw["zeni"], rw["crystals"] = r.get("zeni", 0), r.get("crystals", 0)
                    if r.get("card"):
                        await db.give_card(uid, r["card"])
                        rw["card"] = r["card"]
                    if r.get("unlock"):
                        await db.unlock_form(uid, *r["unlock"])
                        rw["unlock"] = r["unlock"]
                    await db.update(uid, cleared=u["cleared"] + [b["stage"]])
                else:
                    rw["zeni"] = stage["reward"].get("zeni", 0) // 4
            else:
                rw["zeni"] = 50
            await db.add(uid, rw["crystals"], rw["zeni"])
            b["rewards"][0] = rw
            return

        k = 32 if b["mode"] == "pvp" else 16
        ra = [s.get("rating", 1000) for s in b["sides"]]
        for i, s in enumerate(b["sides"]):
            if s.get("ai"):
                continue
            exp = 1 / (1 + 10 ** ((ra[1 - i] - ra[i]) / 400))
            score = 1 if b["winner"] == i else 0.5 if b["winner"] is None else 0
            delta = round(k * (score - exp))
            win = b["winner"] == i
            zeni, cr = (300, 30) if win else (100, 0)
            u = await db.user(s["uid"])
            await db.update(s["uid"], rating=max(0, u["rating"] + delta),
                            wins=u["wins"] + int(win), losses=u["losses"] + int(b["winner"] == 1 - i))
            await db.add(s["uid"], cr, zeni)
            b["rewards"][i] = {"win": win, "rating": delta, "zeni": zeni, "crystals": cr}

    # ━━━━━━━━━━ CORS + авторизация ━━━━━━━━━━
    def cors_headers(request):
        origin = request.headers.get("Origin", "")
        if origin and (origin in config.ALLOWED_ORIGINS or config.DEV_MODE):
            return {"Access-Control-Allow-Origin": origin, "Vary": "Origin",
                    "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
                    "Access-Control-Allow-Headers": "Content-Type, X-Init-Data",
                    "Access-Control-Max-Age": "86400"}
        return {}

    @web.middleware
    async def mw(request, handler):
        if request.method == "OPTIONS":
            return web.Response(status=204, headers=cors_headers(request))
        if request.path.startswith("/api/"):
            init = request.headers.get("X-Init-Data", "")
            user = validate_init_data(init, config.BOT_TOKEN, config.INIT_DATA_MAX_AGE)
            if user is None and config.DEV_MODE and not init:
                user = {"id": 1, "first_name": "Dev"}
            if user is None:
                resp = err("unauthorized", 401)
            else:
                name = (user.get("first_name") or user.get("username") or "Боец")[:32]
                request["uid"] = int(user["id"])
                request["u"] = await db.get_or_create(int(user["id"]), name)
                try:
                    resp = await handler(request)
                except web.HTTPException as ex:
                    resp = ex
        else:
            resp = await handler(request)
        resp.headers.update(cors_headers(request))
        return resp

    # ━━━━━━━━━━ служебное ━━━━━━━━━━
    @routes.get("/health")
    async def health(_):
        return web.json_response({"ok": True, "time": int(time.time())})

    # ━━━━━━━━━━ профиль ━━━━━━━━━━
    @routes.post("/api/me")
    async def me(request):
        p = await profile(request["uid"])
        p["content"] = {
            "characters": C.CHARACTERS, "chapters": C.CHAPTERS, "elements": C.ELEMENTS, "events": C.EVENTS,
            "oc_races": C.OC_RACES, "oc_styles": C.OC_STYLES, "oc_points": C.OC_POINTS,
            "oc_point_max": C.OC_POINT_MAX, "oc_per_point": C.OC_PER_POINT,
            "oc_look": C.OC_LOOK, "oc_look_default": C.OC_LOOK_DEFAULT,
            "summon_cost": C.SUMMON_COST, "summon_cost_10": C.SUMMON_COST_10,
            "rates": C.RARITY_RATES, "max_level": C.MAX_LEVEL, "train_cost": C.TRAIN_COST_PER_LEVEL,
            "daily": {"crystals": C.DAILY_CRYSTALS, "zeni": C.DAILY_ZENI},
            "costs": {"blast": C.BLAST_COST, "ult": C.ULT_COST},
        }
        return web.json_response(p)

    @routes.post("/api/daily")
    async def daily(request):
        u = request["u"]
        if u["last_daily"] == today():
            return err("Награда уже получена сегодня")
        await db.update(u["id"], last_daily=today())
        await db.add(u["id"], C.DAILY_CRYSTALS, C.DAILY_ZENI)
        return web.json_response(await profile(u["id"]))

    @routes.post("/api/missions/claim")
    async def claim(request):
        u = request["u"]
        mid = (await body(request)).get("id")
        ms = next((x for x in C.MISSIONS if x["id"] == mid), None)
        if not ms:
            return err("Нет такой миссии")
        m = db.missions_state(u)
        if mid in m["claimed"]:
            return err("Награда уже получена")
        if m["p"].get(ms["stat"], 0) < ms["goal"]:
            return err("Миссия ещё не выполнена")
        m["claimed"].append(mid)
        await db.update(u["id"], missions=m)
        await db.add(u["id"], ms["reward"].get("crystals", 0), ms["reward"].get("zeni", 0))
        return web.json_response(await profile(u["id"]))

    @routes.post("/api/summon")
    async def summon(request):
        u = request["u"]
        n = 10 if (await body(request)).get("count") == 10 else 1
        cost = C.SUMMON_COST_10 if n == 10 else C.SUMMON_COST
        if u["crystals"] < cost:
            return err("Не хватает кристаллов")
        await db.add(u["id"], -cost, 0)
        by_rar = {}
        for cid, ch in C.CHARACTERS.items():
            by_rar.setdefault(ch["rarity"], []).append(cid)
        rars = [r for r in C.RARITY_RATES if r in by_rar]
        rolled = [random.choices(rars, [C.RARITY_RATES[r] for r in rars])[0] for _ in range(n)]
        if n == 10 and all(r in ("C", "R") for r in rolled):
            rolled[-1] = "SR" if "SR" in by_rar else rolled[-1]
        results = []
        for r in rolled:
            cid = random.choice(by_rar[r])
            results.append({"cid": cid, "result": await db.give_card(u["id"], cid)})
        p = await profile(u["id"])
        p["results"] = results
        return web.json_response(p)

    @routes.post("/api/team")
    async def set_team(request):
        u = request["u"]
        team = (await body(request)).get("team")
        cards = await db.cards(u["id"])
        if not isinstance(team, list) or not 1 <= len(team) <= 3 or len(set(team)) != len(team):
            return err("Команда — от 1 до 3 разных бойцов")
        for cid in team:
            if not ((cid == "oc" and u["oc"]) or cid in cards):
                return err("У тебя нет этой карты")
        await db.update(u["id"], team=team)
        return web.json_response(await profile(u["id"]))

    @routes.post("/api/train")
    async def train(request):
        u = request["u"]
        cid = (await body(request)).get("cid")
        if cid == "oc" and u["oc"]:
            lvl = u["oc"].get("level", 1)
        else:
            cards = await db.cards(u["id"])
            if cid not in cards:
                return err("Нет такой карты")
            lvl = cards[cid]["level"]
        if lvl >= C.MAX_LEVEL:
            return err("Максимальный уровень")
        cost = lvl * C.TRAIN_COST_PER_LEVEL
        if u["zeni"] < cost:
            return err("Не хватает зени")
        await db.add(u["id"], 0, -cost)
        if cid == "oc":
            await db.update(u["id"], oc=dict(u["oc"], level=lvl + 1))
        else:
            await db.set_card(u["id"], cid, level=lvl + 1)
        return web.json_response(await profile(u["id"]))

    @routes.post("/api/oc")
    async def save_oc(request):
        u = request["u"]
        d = await body(request)
        name = re.sub(r"\s+", " ", str(d.get("name", ""))).strip()[:16]
        race, style, color = d.get("race"), d.get("style"), str(d.get("color", ""))
        pts = d.get("points") if isinstance(d.get("points"), dict) else {}
        if len(name) < 2:
            return err("Имя от 2 до 16 символов")
        if race not in C.OC_RACES or style not in C.OC_STYLES:
            return err("Неверная раса или стиль")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            return err("Неверный цвет")
        try:
            pts = {k: int(pts.get(k, 0)) for k in ("hp", "atk", "df")}
        except (TypeError, ValueError):
            return err("Неверные очки")
        if any(not 0 <= v <= C.OC_POINT_MAX for v in pts.values()) or sum(pts.values()) > C.OC_POINTS:
            return err("Неверное распределение очков")
        look_in = d.get("look") if isinstance(d.get("look"), dict) else {}
        look = dict(C.OC_LOOK_DEFAULT)
        for k in ("hair", "build", "extra"):
            if look_in.get(k) in C.OC_LOOK[k]:
                look[k] = look_in[k]
        for k in C.OC_LOOK["colors"]:
            v = str(look_in.get(k, ""))
            if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
                look[k] = v
        prev = u["oc"] or {}
        oc = {"name": name, "race": race, "style": style, "color": color, "points": pts, "look": look,
              "level": prev.get("level", 1), "art": prev.get("art", "")}
        await db.update(u["id"], oc=oc)
        return web.json_response(await profile(u["id"]))

    @routes.post("/api/leaderboard")
    async def leaderboard(_):
        return web.json_response({"top": await db.leaderboard()})

    # ━━━━━━━━━━ бои ━━━━━━━━━━
    async def add_battle(b):
        await store.save(b)
        for s in b["sides"]:
            if not s.get("ai"):
                await store.set_user_battle(s["uid"], b["id"])

    async def get_battle(request, d):
        bid = d.get("id")
        b = await store.get(bid) if isinstance(bid, str) else None
        if not b:
            return None, None, err("Бой не найден", 404)
        i = side_of(b, request["uid"])
        if i is None:
            return None, None, err("Это не твой бой", 403)
        return b, i, None

    async def battle_op(request, op):
        d = await body(request)
        async with store.lock("b:" + str(d.get("id"))):
            b, i, e = await get_battle(request, d)
            if e:
                return e
            op(b, i, d)
            await settle(b)
            await store.save(b)
        return web.json_response(E.view(b, i))

    @routes.post("/api/pve/start")
    async def pve_start(request):
        u = request["u"]
        sid = (await body(request)).get("stage")
        if sid not in C.STAGES:
            return err("Нет такого этапа")
        if not C.stage_available(sid, u["cleared"]):
            return err("Сначала пройди предыдущий этап")
        if await store.user_battle(u["id"]):
            return err("Ты уже в бою")
        team = await team_fighters(u)
        if not team:
            return err("Собери команду")
        st = C.STAGES[sid]
        enemies = [E.make_fighter(e["cid"], e["max_form"], e["level"], e["form"], hpx=e["hpx"]) for e in st["enemies"]]
        b = E.new_battle("pve", [
            {"uid": u["id"], "name": u["name"], "team": team},
            {"uid": 0, "name": st["title"], "team": enemies, "ai": True, "diff": st["diff"]},
        ], stage=sid)
        await add_battle(b)
        return web.json_response(E.view(b, 0))

    @routes.post("/api/battle/state")
    async def battle_state(request):
        return await battle_op(request, lambda b, i, d: E.tick(b))

    @routes.post("/api/battle/act")
    async def battle_act(request):
        def op(b, i, d):
            E.tick(b)
            E.submit(b, i, d.get("action"))
        return await battle_op(request, op)

    @routes.post("/api/battle/clash")
    async def battle_clash(request):
        def op(b, i, d):
            E.tick(b)
            E.submit_clash(b, i, d.get("taps"))
        return await battle_op(request, op)

    @routes.post("/api/battle/surrender")
    async def battle_surrender(request):
        return await battle_op(request, lambda b, i, d: E.surrender(b, i))

    # ━━━━━━━━━━ PvP ━━━━━━━━━━
    @routes.post("/api/pvp/queue")
    async def pvp_queue(request):
        u = request["u"]
        uid = u["id"]
        async with store.lock("queue"):
            cur = await store.user_battle(uid)
            if cur:
                return web.json_response({"status": "matched", "battle": cur})
            if not u["team"]:
                return err("Собери команду")
            since = await store.queue_join(uid)
            other = await store.queue_other(uid)
            if other is not None:
                ou = await db.user(other)
                await store.queue_leave(other, uid)
                b = E.new_battle("pvp", [
                    {"uid": other, "name": ou["name"], "team": await team_fighters(ou), "rating": ou["rating"]},
                    {"uid": uid, "name": u["name"], "team": await team_fighters(u), "rating": u["rating"]},
                ])
                await add_battle(b)
                return web.json_response({"status": "matched", "battle": b["id"]})
            waited = time.time() - since
            if waited >= GHOST_WAIT:
                await store.queue_leave(uid)
                opp = await db.random_opponent(uid)
                if opp and opp["team"]:
                    oteam, oname, orating = await team_fighters(opp), f'👻 {opp["name"]}', opp["rating"]
                else:
                    oteam = [E.make_fighter(e["cid"], e["max_form"], e["level"], e["form"]) for e in C.GHOST_PRESET]
                    oname, orating = "👻 Тень Арены", 1000
                b = E.new_battle("ghost", [
                    {"uid": uid, "name": u["name"], "team": await team_fighters(u), "rating": u["rating"]},
                    {"uid": 0, "name": oname, "team": oteam, "ai": True, "diff": 3, "rating": orating},
                ])
                await add_battle(b)
                return web.json_response({"status": "matched", "battle": b["id"]})
            return web.json_response({"status": "waiting", "waited": round(waited),
                                      "ghost_in": round(GHOST_WAIT - waited)})

    @routes.post("/api/pvp/leave")
    async def pvp_leave(request):
        async with store.lock("queue"):
            await store.queue_leave(request["uid"])
        return web.json_response({"ok": True})

    # ━━━━━━━━━━ раздача сайта (если фронт хостится на том же сервере) ━━━━━━━━━━
    @routes.get("/")
    async def index(_):
        if (WEBAPP_DIR / "index.html").is_file():
            return web.FileResponse(WEBAPP_DIR / "index.html")
        return web.json_response({"name": "ASCEND API", "ok": True, "site": config.WEBAPP_URL})

    @routes.get("/{path:.+}")
    async def static(request):
        rel = request.match_info["path"]
        if rel.startswith("static/"):  # совместимость со старыми ссылками
            rel = rel[7:]
        p = (WEBAPP_DIR / rel).resolve()
        if WEBAPP_DIR.resolve() not in p.parents or not p.is_file() or p.suffix.lower() not in STATIC_TYPES:
            raise web.HTTPNotFound()
        return web.FileResponse(p)

    app = web.Application(middlewares=[mw])
    app.add_routes(routes)
    return app
