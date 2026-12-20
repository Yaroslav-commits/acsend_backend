import json
from datetime import datetime, timezone

import aiosqlite

from . import content as C

JSON_FIELDS = ("cleared", "team", "oc", "missions")


def today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class DB:
    def __init__(self):
        self.conn: aiosqlite.Connection | None = None

    async def init(self, path):
        self.conn = await aiosqlite.connect(path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, name TEXT, crystals INTEGER, zeni INTEGER,
            rating INTEGER DEFAULT 1000, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0,
            last_daily TEXT DEFAULT '', cleared TEXT DEFAULT '[]', team TEXT DEFAULT '[]',
            oc TEXT DEFAULT 'null', missions TEXT DEFAULT '{}', created TEXT);
        CREATE TABLE IF NOT EXISTS cards(
            user_id INTEGER, cid TEXT, max_form INTEGER DEFAULT 0, level INTEGER DEFAULT 1,
            PRIMARY KEY(user_id, cid));
        """)
        # миграции для старых баз
        async with self.conn.execute("PRAGMA table_info(users)") as cur:
            cols = {r["name"] for r in await cur.fetchall()}
        if "missions" not in cols:
            await self.conn.execute("ALTER TABLE users ADD COLUMN missions TEXT DEFAULT '{}'")
        await self.conn.commit()

    async def close(self):
        if self.conn:
            await self.conn.close()

    @staticmethod
    def _row(r):
        if r is None:
            return None
        d = dict(r)
        for k in JSON_FIELDS:
            d[k] = json.loads(d[k]) if d.get(k) else ({} if k == "missions" else None)
        return d

    async def user(self, uid):
        async with self.conn.execute("SELECT * FROM users WHERE id=?", (uid,)) as cur:
            return self._row(await cur.fetchone())

    async def get_or_create(self, uid, name):
        u = await self.user(uid)
        if u:
            if name and u["name"] != name:
                await self.update(uid, name=name)
                u["name"] = name
            return u
        await self.conn.execute(
            "INSERT INTO users(id,name,crystals,zeni,team,created) VALUES(?,?,?,?,?,?)",
            (uid, name, C.STARTER_CRYSTALS, C.STARTER_ZENI, json.dumps(C.STARTER_TEAM),
             datetime.now(timezone.utc).isoformat()))
        for cid in C.STARTER_CARDS:
            await self.conn.execute("INSERT OR IGNORE INTO cards(user_id,cid) VALUES(?,?)", (uid, cid))
        await self.conn.commit()
        return await self.user(uid)

    async def update(self, uid, **fields):
        if not fields:
            return
        vals = [json.dumps(v, ensure_ascii=False) if k in JSON_FIELDS else v for k, v in fields.items()]
        sets = ",".join(f"{k}=?" for k in fields)
        await self.conn.execute(f"UPDATE users SET {sets} WHERE id=?", (*vals, uid))
        await self.conn.commit()

    async def add(self, uid, crystals=0, zeni=0):
        await self.conn.execute("UPDATE users SET crystals=crystals+?, zeni=zeni+? WHERE id=?",
                                (crystals, zeni, uid))
        await self.conn.commit()

    async def cards(self, uid):
        async with self.conn.execute("SELECT cid,max_form,level FROM cards WHERE user_id=?", (uid,)) as cur:
            return {r["cid"]: {"max_form": r["max_form"], "level": r["level"]}
                    for r in await cur.fetchall() if r["cid"] in C.CHARACTERS}

    async def give_card(self, uid, cid):
        """'new' | 'dupe' | 'max'"""
        async with self.conn.execute("SELECT level FROM cards WHERE user_id=? AND cid=?", (uid, cid)) as cur:
            r = await cur.fetchone()
        if r is None:
            await self.conn.execute("INSERT INTO cards(user_id,cid) VALUES(?,?)", (uid, cid))
            res = "new"
        elif r["level"] < C.MAX_LEVEL:
            await self.conn.execute("UPDATE cards SET level=level+1 WHERE user_id=? AND cid=?", (uid, cid))
            res = "dupe"
        else:
            await self.conn.execute("UPDATE users SET crystals=crystals+? WHERE id=?", (C.DUPE_MAX_REFUND, uid))
            res = "max"
        await self.conn.commit()
        return res

    async def unlock_form(self, uid, cid, form):
        await self.conn.execute("INSERT OR IGNORE INTO cards(user_id,cid) VALUES(?,?)", (uid, cid))
        await self.conn.execute("UPDATE cards SET max_form=MAX(max_form,?) WHERE user_id=? AND cid=?",
                                (form, uid, cid))
        await self.conn.commit()

    async def set_card(self, uid, cid, level=None, max_form=None):
        await self.conn.execute("INSERT OR IGNORE INTO cards(user_id,cid) VALUES(?,?)", (uid, cid))
        if level is not None:
            await self.conn.execute("UPDATE cards SET level=? WHERE user_id=? AND cid=?", (level, uid, cid))
        if max_form is not None:
            await self.conn.execute("UPDATE cards SET max_form=? WHERE user_id=? AND cid=?", (max_form, uid, cid))
        await self.conn.commit()

    # ---------- миссии ----------
    @staticmethod
    def missions_state(u):
        m = u.get("missions") or {}
        if m.get("date") != today():
            m = {"date": today(), "p": {}, "claimed": []}
        return m

    async def track(self, uid, stats: dict):
        u = await self.user(uid)
        m = self.missions_state(u)
        for k, v in stats.items():
            if v:
                m["p"][k] = m["p"].get(k, 0) + v
        await self.update(uid, missions=m)

    async def leaderboard(self, limit=20):
        async with self.conn.execute(
                "SELECT id,name,rating,wins,losses FROM users ORDER BY rating DESC LIMIT ?", (limit,)) as cur:
            return [dict(r) for r in await cur.fetchall()]

    async def rank(self, rating):
        async with self.conn.execute("SELECT COUNT(*)+1 c FROM users WHERE rating>?", (rating,)) as cur:
            return (await cur.fetchone())["c"]

    async def random_opponent(self, exclude):
        async with self.conn.execute(
                "SELECT id FROM users WHERE id!=? ORDER BY RANDOM() LIMIT 1", (exclude,)) as cur:
            r = await cur.fetchone()
        return await self.user(r["id"]) if r else None

    async def count_users(self):
        async with self.conn.execute("SELECT COUNT(*) c FROM users") as cur:
            return (await cur.fetchone())["c"]
