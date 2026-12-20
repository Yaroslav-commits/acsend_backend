"""
Весь игровой контент ASCEND: бойцы, формы, ульты, пассивки, сюжет, миссии, события арены.

━━━ Как добавить бойца ━━━
Скопируй любой блок в CHARACTERS и поменяй значения. Обязательные поля:
  name, title, rarity (C/R/SR/UR/LR), element (ключ из ELEMENTS), color (#hex),
  hp, atk, df, lore, forms (список F(...)), ult (U(...)), passive (P(...)), quotes.
Боец автоматически попадёт в Призыв по своей редкости.

━━━ Арт ━━━
У каждой формы есть поле art — путь к картинке относительно папки webapp,
например F("Тлеющий Рывок", "焔", 1.35, 3, art="art/ren_1.webp"). Формат 3:4 (600×800).
Пустой art → стилизованная манга-заглушка с иероглифом.
"""


def F(name, glyph, mult=1.0, cost=0, art=""):
    """Форма: название, иероглиф, множитель силы, цена трансформации в ки, арт."""
    return {"name": name, "glyph": glyph, "mult": mult, "cost": cost, "art": art}


def U(name, desc, fx, mult, **params):
    """Ульта (5 ки). fx — тип эффекта, обрабатывается в engine.py."""
    return {"name": name, "desc": desc, "fx": fx, "mult": mult, **params}


def P(name, desc, kind):
    """Пассивка. kind — тип, обрабатывается в engine.py."""
    return {"name": name, "desc": desc, "kind": kind}


ELEMENTS = {
    "fire": "🔥", "storm": "⚡", "light": "☀️", "earth": "⛰️", "tech": "⚙️", "ice": "❄️",
    "void": "🌑", "wind": "🌀", "spirit": "✨", "might": "💪", "water": "🌊", "iron": "🔨",
}

ULT_COST = 5
BLAST_COST = 2

CHARACTERS = {
    # ───────── стартовые ─────────
    "ren": dict(
        name="Рэн Кайго", title="Наследник Пламени", rarity="UR", element="fire",
        color="#ff4d1f", hp=1050, atk=125, df=60,
        lore="Сирота из деревни Каэн. В его крови спит пламя древнего рода Восходящих.",
        forms=[F("Базовая", "炎"), F("Тлеющий Рывок", "焔", 1.35, 3),
               F("Багровое Восхождение", "紅", 1.75, 5), F("Зенит", "極", 2.3, 8)],
        ult=U("Багровая Комета", "x2.5 урона и поджог на 3 хода", "burn", 2.5, turns=3),
        passive=P("Неугасимый", "Ниже 30% HP — урон +25%", "lowhp_dmg"),
        quotes={"start": "Я не отступлю!", "ult": "Гори ярче, пламя!", "transform": "Это ещё не мой предел!",
                "ko": "Пламя… не гаснет…"}),
    "jin": dict(
        name="Дзин Ураги", title="Мастер Приливов", rarity="SR", element="water",
        color="#2fa8ff", hp=980, atk=118, df=66,
        lore="Рыбак с туманного побережья. Ки течёт сквозь него, как море: то штиль, то шторм.",
        forms=[F("Базовая", "水"), F("Прилив", "潮", 1.35, 3), F("Цунами", "濤", 1.8, 6)],
        ult=U("Великая Волна", "x2.1 урона и +4 ки себе", "tide", 2.1, ki=4),
        passive=P("Течение", "Заряд даёт +4 ки вместо +3", "charge_plus"),
        quotes={"start": "Море спокойно. Пока.", "ult": "Волна, накрой их!", "transform": "Прилив поднимается!",
                "ko": "Отлив…"}),
    "goro": dict(
        name="Горо Тэцу", title="Стальной Кулак", rarity="R", element="iron",
        color="#e0a83a", hp=1150, atk=112, df=72,
        lore="Кузнец, закаливший кулаки в горне. Каждый его удар звучит как молот о наковальню.",
        forms=[F("Базовая", "鉄"), F("Раскалённый Металл", "熱", 1.35, 3)],
        ult=U("Молот Горна", "x2.6 урона и −30% защиты врагу на 2 хода", "crush", 2.6, turns=2),
        passive=P("Кованые кулаки", "Удары наносят +20% урона", "strike_plus"),
        quotes={"start": "Сейчас перекую тебя.", "ult": "НА НАКОВАЛЬНЮ!", "transform": "Металл раскалён!",
                "ko": "Треснул… молот…"}),
    "toru": dict(
        name="Тору", title="Монах Горы", rarity="R", element="earth",
        color="#c98b4a", hp=1200, atk=95, df=80,
        lore="Молчаливый монах. Его кожа крепче скалы, на которой он медитирует.",
        forms=[F("Базовая", "岩"), F("Каменная Кожа", "鋼", 1.3, 3), F("Гора-Бог", "山", 1.7, 6)],
        ult=U("Гора Непоколебимая", "x1.4 урона и щит 35% HP на 2 хода", "shield", 1.4, shield=0.35, turns=2),
        passive=P("Камень и вода", "Удачный блок: полная контратака и +1 ки", "counter_plus"),
        quotes={"start": "…", "ult": "Гора не движется.", "transform": "Камень просыпается.",
                "ko": "Гора… осыпалась."}),
    "mira": dict(
        name="Мира Сол", title="Дитя Рассвета", rarity="SR", element="light",
        color="#ffc43d", hp=900, atk=120, df=60,
        lore="Учёная и боец. Собирает свет в ладонях, как другие собирают воду.",
        forms=[F("Базовая", "光"), F("Солнечный Венец", "陽", 1.35, 3), F("Сверхновая", "星", 1.8, 6)],
        ult=U("Рассвет", "x1.6 урона и лечение всей команды на 20%", "team_heal", 1.6, heal=0.2),
        passive=P("Свет надежды", "Восстанавливает 3% HP каждый ход", "regen"),
        quotes={"start": "Посмотрим, что ты умеешь.", "ult": "Да будет рассвет!", "transform": "Солнце внутри меня!",
                "ko": "Свет… меркнет…"}),
    # ───────── из призыва и сюжета ─────────
    "vael": dict(
        name="Ваэль", title="Принц Бури", rarity="UR", element="storm",
        color="#4f7dff", hp=1000, atk=130, df=65,
        lore="Последний принц павшего небесного царства. Гордость — его топливо.",
        forms=[F("Базовая", "雷"), F("Железная Гордость", "誇", 1.35, 3),
               F("Восхождение Бури", "轟", 1.75, 5), F("Буря Без Предела", "神", 2.25, 8)],
        ult=U("Гнев Бури", "x2.2 урона и оглушение на 1 ход", "stun", 2.2, turns=1),
        passive=P("Гордость принца", "Каждый стак комбо даёт +20% вместо +15%", "combo_plus"),
        quotes={"start": "На колени перед принцем.", "ult": "Небо, разорвись!", "transform": "Смотри на истинную бурю!",
                "ko": "Невозможно… я — принц…"}),
    "nyx": dict(
        name="Никс Морроу", title="Император Льда", rarity="UR", element="ice",
        color="#5fe3ff", hp=950, atk=135, df=65,
        lore="Правит ледяной империей из тысячи миров. Сбрасывает оболочки, как змея кожу.",
        forms=[F("Базовая", "氷"), F("Вторая Оболочка", "凍", 1.4, 3), F("Абсолютный Ноль", "絶", 1.9, 6)],
        ult=U("Абсолютный Холод", "x2.2 урона, −3 ки врагу и заморозка: 2 хода без заряда", "freeze", 2.2, turns=2, drain=3),
        passive=P("Холодный расчёт", "Каждое прочтение даёт +1 ки", "read_ki"),
        quotes={"start": "Как мило. Ещё одна игрушка.", "ult": "Замри навечно.", "transform": "Эта оболочка мне тесна.",
                "ko": "Холод… покидает…"}),
    "zeth": dict(
        name="Зет Пожиратель", title="Голод Пустоты", rarity="LR", element="void",
        color="#a43bff", hp=1150, atk=140, df=70,
        lore="Существо из трещины между мирами. Поглощает силу побеждённых.",
        forms=[F("Личинка", "虫"), F("Совершенство", "完", 1.5, 4), F("Пустота", "無", 2.1, 7)],
        ult=U("Поглощение", "x2.4 урона, лечит 50% нанесённого и крадёт 2 ки", "absorb", 2.4, heal=0.5, steal=2),
        passive=P("Голод", "Лечит 8% от любого нанесённого урона", "lifesteal"),
        quotes={"start": "Ты пахнешь силой…", "ult": "Стань частью меня.", "transform": "Я СОВЕРШЕНСТВО.",
                "ko": "Пустота… зовёт…"}),
    "kuro": dict(
        name="KRG-09 «Курогане»", title="Боевой Андроид", rarity="SR", element="tech",
        color="#9aa4b5", hp=1000, atk=115, df=75,
        lore="Прототип армии, сбежавший от создателей. Учится быть человеком.",
        forms=[F("Базовая", "機"), F("Протокол Ω", "零", 1.35, 3), F("Перегрузка", "壊", 1.8, 6)],
        ult=U("Протокол Разрушения", "x2.0 урона сквозь защиту и −3 ки врагу", "pierce", 2.0, drain=3),
        passive=P("Бронеплиты", "Получает на 12% меньше урона от залпов и ульт", "beam_resist"),
        quotes={"start": "Цель захвачена.", "ult": "Протокол: разрушение.", "transform": "Ограничители сняты.",
                "ko": "Систем… сбой…"}),
    "hoshi": dict(
        name="Мастер Хоси", title="Старый Учитель", rarity="SR", element="spirit",
        color="#7dffb0", hp=950, atk=115, df=70,
        lore="Ему триста лет. Говорят, в бою он на миг снова становится молодым.",
        forms=[F("Базовая", "師"), F("Пик Молодости", "若", 1.5, 4)],
        ult=U("Шквал Ладоней", "5 ударов по x0.55, каждый может стать критом", "multi", 0.55, hits=5),
        passive=P("Мастерство", "Шанс крита 25%", "crit"),
        quotes={"start": "Хо-хо. Покажи стойку.", "ult": "Шквал ладоней!", "transform": "Вспомню-ка молодость!",
                "ko": "Хо… неплохо, малыш."}),
    "lyra": dict(
        name="Лира Кай", title="Клинок Ветра", rarity="R", element="wind",
        color="#3dffc8", hp=850, atk=125, df=45,
        lore="Наёмная убийца, которая ни разу не промахнулась. Пока не встретила Рэна.",
        forms=[F("Базовая", "風"), F("Шторм Клинков", "嵐", 1.4, 3)],
        ult=U("Танец Клинков", "x2.2 урона и +2 к комбо", "combo", 2.2, combo=2),
        passive=P("Тень", "20% шанс увернуться от удара", "dodge"),
        quotes={"start": "Ты даже не увидишь.", "ult": "Танцуй со мной.", "transform": "Ветер на моей стороне.",
                "ko": "Промахнулась… впервые."}),
    "bago": dict(
        name="Баго", title="Громила Пустошей", rarity="C", element="might",
        color="#ff7a7a", hp=1100, atk=105, df=55,
        lore="Собирает дань с деревень. Сильный, глупый, но с честью.",
        forms=[F("Базовая", "力"), F("Берсерк", "狂", 1.4, 4)],
        ult=U("Сокрушитель", "x2.0 урона, до +100% по мере потери HP", "execute", 2.0, bonus=1.0),
        passive=P("Ярость берсерка", "Шкала ярости копится на 50% быстрее", "rage"),
        quotes={"start": "Плати дань!", "ult": "БАГО КРУШИТ!", "transform": "РРРАААА!", "ko": "Ладно… ты сильный."}),
}

STARTER_CARDS = ["ren", "jin", "goro", "toru", "mira"]
STARTER_TEAM = ["ren", "jin", "goro"]
STARTER_CRYSTALS = 1500
STARTER_ZENI = 1000

# ---------- Призыв ----------
SUMMON_COST = 300
SUMMON_COST_10 = 2700
RARITY_RATES = {"C": 45, "R": 30, "SR": 17, "UR": 7, "LR": 1}
MAX_LEVEL = 10
DUPE_MAX_REFUND = 100
TRAIN_COST_PER_LEVEL = 250

DAILY_CRYSTALS = 150
DAILY_ZENI = 500

# ---------- Ежедневные миссии ----------
MISSIONS = [
    {"id": "win3", "name": "Выиграй 3 боя", "goal": 3, "stat": "wins", "reward": {"crystals": 150}},
    {"id": "read10", "name": "Сделай 10 прочтений", "goal": 10, "stat": "reads", "reward": {"crystals": 100}},
    {"id": "ult2", "name": "Используй ульту 2 раза", "goal": 2, "stat": "ults", "reward": {"crystals": 80}},
    {"id": "clash1", "name": "Выиграй клэш лучей", "goal": 1, "stat": "clash_wins", "reward": {"crystals": 80}},
    {"id": "arena1", "name": "Сыграй бой на Арене", "goal": 1, "stat": "arena", "reward": {"crystals": 100, "zeni": 300}},
    {"id": "tf3", "name": "Трансформируйся 3 раза", "goal": 3, "stat": "transforms", "reward": {"zeni": 600}},
]

# ---------- События арены (каждые 5 ходов, длятся 2 хода) ----------
EVENTS = {
    "storm": {"name": "Буря Ки", "desc": "+1 ки всем в конце хода", "icon": "🌀"},
    "eclipse": {"name": "Затмение", "desc": "Залпы и ульты +40%", "icon": "🌑"},
    "heavy": {"name": "Тяжёлый воздух", "desc": "Удары +30%, заряд слабее", "icon": "🪨"},
    "sacred": {"name": "Священная земля", "desc": "Лечение 5% HP в конце хода", "icon": "⛩️"},
    "chaos": {"name": "Хаос", "desc": "Шанс крита +20%", "icon": "🎲"},
}

# ---------- «Чутьё»: подсказки о намерениях ИИ (бывают обманными!) ----------
TELLS = {
    "strike": ["сжимает кулаки", "переносит вес на переднюю ногу", "хрустит костяшками"],
    "guard": ["уходит в глухую стойку", "прищурился и ждёт", "опускает центр тяжести"],
    "open": ["глубоко вдыхает", "отступает на шаг", "прикрывает глаза"],
    "blast": ["отводит руки назад", "собирает свет в ладонях", "целится раскрытой ладонью"],
    "ult": ["вскидывает руки — аура взрывается!", "копит ки для чего-то огромного!"],
}

# ---------- Свой боец (OC) ----------
OC_MULTS = [(1.0, 0), (1.35, 3), (1.75, 5), (2.3, 8)]
OC_RACES = {
    "solari": dict(name="Солари", desc="Дети звезды. Сильный удар.", hp=950, atk=120, df=60,
                   forms=[("Базовая", "陽"), ("Солнечная Вспышка", "閃"), ("Корона", "冠"), ("Солнце-Бог", "日")]),
    "voidborn": dict(name="Порождённый Пустотой", desc="Хрупкие, но смертоносные.", hp=900, atk=130, df=55,
                     forms=[("Базовая", "影"), ("Тень", "闇"), ("Бездна", "深"), ("Ничто", "虚")]),
    "terran": dict(name="Землянин", desc="Сбалансированы, растут без предела.", hp=1050, atk=115, df=62,
                   forms=[("Базовая", "人"), ("Пробуждение Души", "魂"), ("Озарение", "覚"), ("Небесный", "天")]),
    "mech": dict(name="Мех", desc="Броня и расчёт.", hp=1000, atk=112, df=72,
                 forms=[("Базовая", "機"), ("Апгрейд", "改"), ("Предел", "極"), ("Сингулярность", "核")]),
}
OC_STYLES = {
    "brawler": dict(name="Боец", desc="+8% атаки, +5% HP · удары +20%", atk=1.08, df=1.0, hp=1.05,
                    ult=U("Кулак Восхождения", "x2.2 урона и оглушение на 1 ход", "stun", 2.2, turns=1),
                    passive=P("Кулачный бой", "Удары наносят +20% урона", "strike_plus")),
    "blaster": dict(name="Стрелок ки", desc="+15% атаки, −10% защиты · лучи +15%", atk=1.15, df=0.9, hp=1.0,
                    ult=U("Сверхволна", "x2.0 урона сквозь защиту и −3 ки врагу", "pierce", 2.0, drain=3),
                    passive=P("Концентрация", "Залпы и ульты +15%", "beam_plus")),
    "guardian": dict(name="Страж", desc="+20% защиты, +10% HP · контратаки", atk=0.92, df=1.2, hp=1.1,
                     ult=U("Бастион", "x1.4 урона и щит 35% HP на 2 хода", "shield", 1.4, shield=0.35, turns=2),
                     passive=P("Несокрушимый", "Удачный блок: полная контратака и +1 ки", "counter_plus")),
}
OC_LOOK = {
    "hair": ["spikes", "short", "flow", "mohawk", "topknot", "none"],
    "build": ["lean", "normal", "heavy"],
    "extra": ["none", "scarf", "pads", "cape", "visor"],
    "colors": ["skin", "hair_color", "outfit", "outfit2", "eyes"],
}
OC_LOOK_DEFAULT = {"hair": "topknot", "build": "normal", "extra": "scarf", "skin": "#e9b892",
                   "hair_color": "#e8e2d4", "outfit": "#1f6b5a", "outfit2": "#f2c14e", "eyes": "#7dffe0"}
OC_POINTS = 30
OC_POINT_MAX = 20
OC_PER_POINT = {"hp": 15, "atk": 2, "df": 1.5}


def oc_character(oc: dict) -> dict:
    race = OC_RACES[oc["race"]]
    style = OC_STYLES[oc["style"]]
    pts = oc["points"]
    forms = [F(fname, glyph, mult, cost, oc.get("art", ""))
             for (fname, glyph), (mult, cost) in zip(race["forms"], OC_MULTS)]
    return dict(
        name=oc["name"], title=f'{race["name"]} · {style["name"]}', rarity="OC",
        element="spirit", color=oc["color"],
        hp=round((race["hp"] + pts["hp"] * OC_PER_POINT["hp"]) * style["hp"]),
        atk=round((race["atk"] + pts["atk"] * OC_PER_POINT["atk"]) * style["atk"]),
        df=round((race["df"] + pts["df"] * OC_PER_POINT["df"]) * style["df"]),
        lore="Твой собственный боец. Новые формы открываются за каждую пройденную главу.",
        forms=forms, look=oc.get("look") or OC_LOOK_DEFAULT,
        ult=style["ult"], passive=style["passive"],
        quotes={"start": "Моя легенда начинается здесь.", "ult": "Смотри на мой предел!",
                "transform": "Я превзойду себя!", "ko": "Я… ещё вернусь."},
    )


# ---------- Сюжет ----------
def E(cid, level, form=0, max_form=None, hpx=1.0):
    return {"cid": cid, "level": level, "form": form,
            "max_form": form if max_form is None else max_form, "hpx": hpx}


CHAPTERS = [
    {"id": 1, "title": "Глава I · Искра", "color": "#ff4d1f", "stages": [
        {"id": "1-1", "title": "Пыльная дорога", "diff": 1,
         "story": "Деревня Каэн. Громила Баго пришёл за данью. Рэн сжимает кулаки — и впервые чувствует жар в ладонях.",
         "enemies": [E("bago", 1)], "reward": {"zeni": 300, "crystals": 50}},
        {"id": "1-2", "title": "Тень на крыше", "diff": 1,
         "story": "Баго нанял убийцу. Лира Кай не промахивается — но этой ночью ветер против неё.",
         "enemies": [E("lyra", 2), E("bago", 2)], "reward": {"zeni": 400, "crystals": 50}},
        {"id": "1-3", "title": "Испытание горы", "diff": 2,
         "story": "«Хочешь учиться — победи моего ученика». Мастер Хоси улыбается. Тору уже ждёт на вершине.",
         "enemies": [E("toru", 3, 0, 1), E("hoshi", 2)], "reward": {"zeni": 500, "crystals": 80}},
        {"id": "1-4", "title": "Пробуждение", "diff": 2,
         "story": "Баго и Лира вернулись, чтобы сжечь деревню. Ярость Рэна вырывается наружу — пламя меняет цвет.",
         "enemies": [E("bago", 4, 0, 1), E("lyra", 4, 0, 1)],
         "reward": {"zeni": 800, "crystals": 300, "unlock": ["ren", 1]}},
    ]},
    {"id": 2, "title": "Глава II · Принц Бури", "color": "#4f7dff", "stages": [
        {"id": "2-1", "title": "Падающая звезда", "diff": 2,
         "story": "С неба падает капсула. Из дыма выходит андроид с пустыми глазами.",
         "enemies": [E("kuro", 4)], "reward": {"zeni": 600, "crystals": 80, "unlock": ["jin", 1]}},
        {"id": "2-2", "title": "Гордость", "diff": 3,
         "story": "«Ты — тот, кого называют Восходящим? Смешно». Принц Ваэль пришёл проверить слухи.",
         "enemies": [E("vael", 5, 0, 1)], "reward": {"zeni": 700, "crystals": 100, "unlock": ["goro", 1]}},
        {"id": "2-3", "title": "Протокол Ω", "diff": 3,
         "story": "Курогане теряет контроль — создатели включили протокол уничтожения.",
         "enemies": [E("kuro", 5, 0, 2), E("lyra", 5, 0, 1)], "reward": {"zeni": 800, "crystals": 100}},
        {"id": "2-4", "title": "Буря и Пламя", "diff": 3,
         "story": "Реванш на руинах. Ваэль больше не сдерживается — и Рэн тоже.",
         "enemies": [E("vael", 6, 0, 2), E("kuro", 5, 0, 1)],
         "reward": {"zeni": 1200, "crystals": 400, "unlock": ["ren", 2], "card": "vael"}},
    ]},
    {"id": 3, "title": "Глава III · Абсолютный Ноль", "color": "#5fe3ff", "stages": [
        {"id": "3-1", "title": "Ледяные солдаты", "diff": 3,
         "story": "Армия империи Морроу замораживает города. Старые враги стали её солдатами.",
         "enemies": [E("bago", 6, 0, 1), E("lyra", 6, 0, 1), E("toru", 6, 0, 2)],
         "reward": {"zeni": 900, "crystals": 120, "unlock": ["jin", 2]}},
        {"id": "3-2", "title": "Император", "diff": 4,
         "story": "Никс Морроу спускается с трона лично. Воздух трескается от холода.",
         "enemies": [E("nyx", 7, 0, 1, 1.2)], "reward": {"zeni": 1000, "crystals": 150, "unlock": ["vael", 2]}},
        {"id": "3-3", "title": "Вторая оболочка", "diff": 4,
         "story": "«Это была лишь первая форма». Лёд раскалывается — под ним что-то иное.",
         "enemies": [E("nyx", 7, 1, 2), E("kuro", 7, 0, 2)], "reward": {"zeni": 1100, "crystals": 150}},
        {"id": "3-4", "title": "Союз соперников", "diff": 4,
         "story": "Рэн и Ваэль спина к спине. Никс в последней оболочке — и Мира под его контролем.",
         "enemies": [E("nyx", 8, 1, 2, 1.3), E("mira", 7, 0, 2)],
         "reward": {"zeni": 1500, "crystals": 500, "unlock": ["vael", 3], "card": "nyx"}},
    ]},
    {"id": 4, "title": "Глава IV · Пожиратель", "color": "#a43bff", "stages": [
        {"id": "4-1", "title": "Трещина в небе", "diff": 4,
         "story": "Небо рвётся. Из разлома ползёт личинка — и съедает всё, к чему прикасается.",
         "enemies": [E("zeth", 7), E("bago", 7, 0, 1), E("lyra", 7, 0, 1)],
         "reward": {"zeni": 1200, "crystals": 150}},
        {"id": "4-2", "title": "Поглощение", "diff": 5,
         "story": "Зет поглотил Мастера Хоси. Теперь он знает все его приёмы.",
         "enemies": [E("zeth", 8, 0, 1), E("hoshi", 8, 0, 1)], "reward": {"zeni": 1400, "crystals": 200}},
        {"id": "4-3", "title": "Совершенство", "diff": 5,
         "story": "Совершенная форма. Зет призывает отражения сильнейших противников Рэна.",
         "enemies": [E("zeth", 8, 1, 1), E("nyx", 8, 0, 2), E("kuro", 8, 0, 2)],
         "reward": {"zeni": 1600, "crystals": 250}},
        {"id": "4-4", "title": "Зенит", "diff": 5,
         "story": "Последний бой на краю мира. Пламя Рэна становится белым. Это — Зенит.",
         "enemies": [E("zeth", 10, 1, 2, 1.6)],
         "reward": {"zeni": 3000, "crystals": 1500, "unlock": ["ren", 3], "card": "zeth"}},
    ]},
]

STAGES, STAGE_ORDER = {}, []
for _ch in CHAPTERS:
    for _st in _ch["stages"]:
        _st["chapter"] = _ch["id"]
        STAGES[_st["id"]] = _st
        STAGE_ORDER.append(_st["id"])


def chapters_cleared(cleared: list) -> int:
    return sum(1 for ch in CHAPTERS if all(s["id"] in cleared for s in ch["stages"]))


def stage_available(stage_id: str, cleared: list) -> bool:
    i = STAGE_ORDER.index(stage_id)
    return i == 0 or STAGE_ORDER[i - 1] in cleared


GHOST_PRESET = [E("vael", 3, 0, 1), E("lyra", 3, 0, 1), E("kuro", 3, 0, 1)]
