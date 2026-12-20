"""
Хранилище боёв и PvP-очереди.
REDIS_URL пустой  → всё в памяти процесса (просто, но бои сбрасываются при перезапуске).
REDIS_URL задан   → бои/очередь в Redis: переживают рестарт, можно запускать несколько процессов.
"""
import asyncio
import json
import time
from contextlib import asynccontextmanager

BATTLE_TTL = 3600


class MemoryStore:
    def __init__(self):
        self.battles, self.ub, self.queue = {}, {}, {}
        self.locks: dict[str, asyncio.Lock] = {}

    @asynccontextmanager
    async def lock(self, name):
        lk = self.locks.setdefault(name, asyncio.Lock())
        async with lk:
            yield

    def _gc(self):
        now = time.time()
        for bid in [k for k, b in self.battles.items() if now - b["created"] > BATTLE_TTL]:
            self.battles.pop(bid, None)
            self.locks.pop("b:" + bid, None)

    async def get(self, bid):
        return self.battles.get(bid)

    async def save(self, b):
        self._gc()
        self.battles[b["id"]] = b

    async def user_battle(self, uid):
        bid = self.ub.get(uid)
        if bid and bid not in self.battles:
            self.ub.pop(uid, None)
            return None
        return bid

    async def set_user_battle(self, uid, bid):
        self.ub[uid] = bid

    async def clear_user_battle(self, uid, bid):
        if self.ub.get(uid) == bid:
            self.ub.pop(uid, None)

    async def queue_join(self, uid):
        return self.queue.setdefault(uid, time.time())

    async def queue_other(self, uid):
        return next((x for x in self.queue if x != uid), None)

    async def queue_leave(self, *uids):
        for u in uids:
            self.queue.pop(u, None)


class RedisStore:
    def __init__(self, url):
        import redis.asyncio as redis
        self.r = redis.from_url(url, decode_responses=True)

    @asynccontextmanager
    async def lock(self, name):
        async with self.r.lock("ascend:lock:" + name, timeout=10, blocking_timeout=10):
            yield

    async def get(self, bid):
        raw = await self.r.get("ascend:battle:" + bid)
        return json.loads(raw) if raw else None

    async def save(self, b):
        await self.r.set("ascend:battle:" + b["id"], json.dumps(b, ensure_ascii=False), ex=BATTLE_TTL)

    async def user_battle(self, uid):
        bid = await self.r.get(f"ascend:ub:{uid}")
        if bid and not await self.r.exists("ascend:battle:" + bid):
            await self.r.delete(f"ascend:ub:{uid}")
            return None
        return bid

    async def set_user_battle(self, uid, bid):
        await self.r.set(f"ascend:ub:{uid}", bid, ex=BATTLE_TTL)

    async def clear_user_battle(self, uid, bid):
        if await self.r.get(f"ascend:ub:{uid}") == bid:
            await self.r.delete(f"ascend:ub:{uid}")

    async def queue_join(self, uid):
        await self.r.hsetnx("ascend:queue", str(uid), str(time.time()))
        return float(await self.r.hget("ascend:queue", str(uid)))

    async def queue_other(self, uid):
        for k in await self.r.hkeys("ascend:queue"):
            if int(k) != uid:
                return int(k)
        return None

    async def queue_leave(self, *uids):
        if uids:
            await self.r.hdel("ascend:queue", *[str(u) for u in uids])


def make_store(url):
    return RedisStore(url) if url else MemoryStore()
