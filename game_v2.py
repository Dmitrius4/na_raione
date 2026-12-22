import os, random, re, sqlite3, time
from catalog import AREAS, SUCCESS, FAIL, LEVELS, BAND

DURATION = int(os.getenv('JOB_DURATION','3600'))
if DURATION < 1:
    raise ValueError('JOB_DURATION должен быть положительным числом секунд')
CHANCE = .70
SIDES = {'cop':'👮 Полиция', BAND:'🦹 Бандиты'}
MENU = [['💼 Работать','📁 Профиль'],['🏆 Топ','📖 Помощь']]
CHOICE = [['👮 Полиция','🦹 Бандиты']]
HELP = ('🏙 На районе\n/start — регистрация\n/profile — личное дело\n/work — задание\n/top — общий рейтинг\n/help — команды\n\nВ беседе: /nick Феникс, затем /cop или /bandit.')
ALIASES = {'начать':'start','старт':'start','профиль':'profile','помощь':'help','команды':'help','работать':'work','топ':'top','ник':'nick','полиция':'cop','полицейский':'cop','бандит':'bandit','бандиты':'bandit'}


def clock(seconds):
    h, rest = divmod(max(0,seconds),3600)
    m, s = divmod(rest,60)
    return f'{h:02}:{m:02}:{s:02}'


def rank(p):
    rows = LEVELS[p['side']]
    i = max(i for i,(n,_) in enumerate(rows) if n <= p['xp'])
    low, name = rows[i]
    if i+1 == len(rows):
        return name, 'Высшее звание'
    high, target = rows[i+1]
    pct = 100*(p['xp']-low)//(high-low)
    bar = '▰'*(pct//10)+'▱'*(10-pct//10)
    return name, f'{bar} {pct}%\nДо звания «{target}»: {high-p["xp"]} ⭐'


def profile(p,now):
    name, progress = rank(p)
    wins, losses = p['wins'], p['losses']
    state = '🟢 Свободен' if not p['area'] else f'📍 {p["area"]} · осталось {clock(p["due"]-now)}'
    return (f'📁 ЛИЧНОЕ ДЕЛО · {p["nick"]}\n{SIDES[p["side"]]} · {name}\n⭐ Опыт: {p["xp"]}\n{progress}\n\n'
            f'⚔️ Стычки · побед: {wins}, поражений: {losses}, ничьих: {p["draws"]}\n'
            f'Побед: {wins/max(1,wins+losses+p["draws"]):.0%}\n\n{state}')


class Game:
    def __init__(self,path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.q = self.db.execute
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS players(
          id INTEGER PRIMARY KEY, net TEXT NOT NULL, uid INTEGER NOT NULL,
          nick TEXT, canonical TEXT UNIQUE, side TEXT, clan_id INTEGER,
          xp INTEGER DEFAULT 0, wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0,
          draws INTEGER DEFAULT 0, peer INTEGER, due INTEGER DEFAULT 0, area TEXT,
          UNIQUE(net,uid));
        CREATE INDEX IF NOT EXISTS active ON players(due) WHERE due>0;
        CREATE TABLE IF NOT EXISTS pending(net TEXT,uid INTEGER,peer INTEGER, nick TEXT,PRIMARY KEY(net,uid));
        CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY AUTOINCREMENT,net TEXT,peer INTEGER,
          body TEXT, tries INTEGER DEFAULT 0, retry INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS seen(event TEXT PRIMARY KEY, stamp INTEGER);
        ''')

    def one(self,sql,*args):
        return self.q(sql,args).fetchone()

    def notify(self,net,peer,text):
        self.q('INSERT INTO queue(net,peer,body) VALUES(?,?,?)',(net,peer,text))

    def finish(self,now):
        with self.db:
            for p in self.q('SELECT * FROM players WHERE due>0 AND due<=?',(now,)).fetchall():
                ok = random.random() < CHANCE
                text, value = random.choice((SUCCESS if ok else FAIL)[p['side']])
                xp = max(0,p['xp']+(abs(value) if ok else -abs(value)))
                old = rank(p)[0]
                new = rank(dict(p,xp=xp))[0]
                change = '' if old==new else ('\n🎖 Повышение: ' if xp>p['xp'] else '\nПонижение: ')+new
                result = '✅ Успех' if ok else '❌ Провал'
                self.q('UPDATE players SET xp=?,due=0,area=NULL WHERE id=?',(xp,p['id']))
                self.notify(p['net'],p['peer'], f'{result} · {p["nick"]}\n📍 {p["area"]}\n{text}\n⭐ {xp-p["xp"]:+d} · всего {xp}{change}')
            self.q('DELETE FROM seen WHERE stamp<?',(now-172800,))

    def work(self,p,peer,now):
        if p['due']:
            return 'Задание уже идёт. Осталось '+clock(p['due']-now)
        area = random.choice(AREAS)
        self.q('UPDATE players SET peer=?,area=?,due=? WHERE id=?',(peer,area,now+DURATION,p['id']))
        for enemy in self.q('SELECT * FROM players WHERE area=? AND side<>? AND due>?',(area,p['side'],now)).fetchall():
            a,b = sorted((p,enemy),key=lambda r:-r['xp'])
            if a['xp']==b['xp']:
                self.q('UPDATE players SET draws=draws+1 WHERE id IN (?,?)',(a['id'],b['id']))
                result = 'Ничья'
            else:
                self.q('UPDATE players SET wins=wins+1 WHERE id=?',(a['id'],))
                self.q('UPDATE players SET losses=losses+1 WHERE id=?',(b['id'],))
                result = '🏆 Победа: '+a['nick']
            lines = [f'{SIDES[r["side"]].split()[0]} {r["nick"]} · {rank(r)[0]} · {r["xp"]} ⭐' for r in (p,enemy)]
            for dest in {(p['net'],peer),(enemy['net'],enemy['peer'])}:
                self.notify(*dest,'\n'.join(['⚔️ Стычка · '+area,*lines,result,'Задания продолжаются.']))
        return f'💼 {p["nick"]} на задании\n📍 {area}\n⏳ {clock(DURATION)}'

    def handle(self,net,uid,peer,raw,private,event):
        now = int(time.time())
        self.finish(now)
        who = (net,uid)
        raw = raw.strip()
        plain = raw.lstrip('💼📁🏆📖👮🦹️ ').lstrip('/')
        head,_,arg = plain.partition(' ')
        cmd = ALIASES.get(head.casefold(),head.casefold())
        if arg and cmd!='nick':
            cmd = ''
        if not private and not raw.startswith('/') and net=='tg':
            return
        if not private and cmd not in {'start','nick','profile','work','top','help','cop','bandit'}:
            return
        with self.db:
            if not self.q('INSERT OR IGNORE INTO seen VALUES(?,?)',(event,now)).rowcount:
                return
            p = self.one('SELECT * FROM players WHERE net=? AND uid=?',*who)
            def reply(text,kb=None):
                return text, (kb if kb is not None else MENU if p else None) if private else None
            if cmd=='help':
                return reply(HELP)
            if cmd=='top':
                rows = self.q('SELECT * FROM players ORDER BY xp DESC,id LIMIT 10').fetchall()
                lines = [f'{i}. {SIDES[r["side"]].split()[0]} {r["nick"]} — {r["xp"]} ⭐' for i,r in enumerate(rows,1)]
                if p:
                    pos = self.one('SELECT count(*)+1 FROM players WHERE xp>? OR (xp=? AND id<?)',p['xp'],p['xp'],p['id'])[0]
                    lines.append(f'\nТвоё место: {pos} · {p["xp"]} ⭐')
                return reply('🏆 ТОП ГОРОДА\n'+('\n'.join(lines) or 'Пока нет игроков.'))
            if p:
                if cmd=='work':
                    return reply(self.work(p,peer,now))
                if cmd in ('profile','start'):
                    return reply(profile(p,now))
                if cmd in ('nick','cop','bandit'):
                    return reply('Персонаж уже создан. Имя и сторону изменить нельзя.')
                return reply(HELP) if private else None
            pending = self.one('SELECT * FROM pending WHERE net=? AND uid=? AND peer=?',*who,peer)
            prompt = '🏙 На районе\nПридумай ник: 3–20 символов, русские или английские буквы, цифры, дефис и _.\n'+('Отправь его сообщением.' if private else 'Напиши /nick Феникс')
            if cmd=='start':
                self.q('INSERT OR REPLACE INTO pending VALUES(?,?,?,NULL)',(*who,peer))
                return reply(prompt)
            if pending and pending['nick'] and cmd in ('cop','bandit'):
                nick = pending['nick']
                side = 'cop' if cmd=='cop' else BAND
                self.q('DELETE FROM pending WHERE net=? AND uid=?',who)
                if not self.q('INSERT OR IGNORE INTO players(net,uid,nick,canonical,side) VALUES(?,?,?,?,?)',(*who,nick,nick.casefold(),side)).rowcount:
                    return reply('Ник уже занят. Начни заново: /start')
                return reply(f'Добро пожаловать, {nick}!\n{SIDES[side]} · {LEVELS[side][0][1]}\nПервое задание: /work',MENU)
            if cmd=='nick' or (private and pending and not pending['nick'] and not raw.startswith('/')):
                nick = arg.strip() if cmd=='nick' else raw
                if not re.fullmatch('[A-Za-zА-Яа-яЁё0-9_-]{3,20}',nick):
                    return reply(prompt)
                if self.one('SELECT 1 FROM players WHERE canonical=?',nick.casefold()):
                    return reply('Этот ник занят. Попробуй другой: /nick Север')
                self.q('INSERT OR REPLACE INTO pending VALUES(?,?,?,?)',(*who,peer,nick))
                return reply(f'{nick}, выбери сторону навсегда:\n👮 Полиция — /cop\n🦹 Бандиты — /bandit',CHOICE)
            return reply('Для регистрации отправь /start')
