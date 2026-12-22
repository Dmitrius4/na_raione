import asyncio, json, os, random, re, time
from pathlib import Path
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from dotenv import load_dotenv
load_dotenv()
from game_v2 import Game, DURATION


class VKError(Exception):
    pass


def report(label,e):
    print(label, type(e).__name__, str(e) if isinstance(e,VKError) else '',flush=True)


async def main():
    root = Path(os.getenv('DATA_DIR') or 'data')
    root.mkdir(parents=True,exist_ok=True)
    game = Game(root/'game_v2.db')
    bot = Bot(os.environ['BOT_TOKEN'])
    dp = Dispatcher()
    group = int(os.environ['VK_GROUP_ID'])
    token = os.environ['VK_TOKEN']
    session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40))
    print('На районе v2 · база готова · задание, сек.:',DURATION)

    async def api(method,**params):
        async with session.post('https://api.vk.com/method/'+method,data=dict(params,access_token=token,v='5.199')) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None)
        if 'error' in data:
            raise VKError(method+' '+str(data['error'].get('error_code')))
        return data['response']

    async def send(net,peer,text,kb=None,rid=None):
        if net=='tg':
            markup = None
            if kb:
                markup = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=x) for x in row] for row in kb],resize_keyboard=True)
            await bot.send_message(peer,text,reply_markup=markup)
        else:
            opts = {}
            if kb:
                buttons = [[{'action':{'type':'text','label':x},'color':'primary'} for x in row] for row in kb]
                opts['keyboard'] = json.dumps(dict(one_time=False,buttons=buttons),ensure_ascii=False)
            await api('messages.send',peer_id=peer,message=text,random_id=rid or random.randint(1,2147483647),**opts)

    async def receive(net,uid,peer,text,private,event):
        result = game.handle(net,uid,peer,text,private,f'{net}:{peer}:{event}')
        if result:
            await send(net,peer,*result)

    @dp.message(F.text)
    async def telegram(m):
        if not m.from_user or m.from_user.is_bot or m.sender_chat:
            return
        text = m.text.strip()
        first,_,tail = text.partition(' ')
        if first.startswith('/') and '@' in first:
            cmd,_,name = first.partition('@')
            if name.lower() != (await bot.me()).username.lower():
                return
            text = (cmd+' '+tail).strip()
        await receive('tg',m.from_user.id,m.chat.id,text,m.chat.type=='private',m.message_id)

    async def vk():
        while True:
            try:
                info = await api('groups.getLongPollServer',group_id=group)
                ts = info['ts']
                print('VK Long Poll подключён')
                while True:
                    params = dict(act='a_check',key=info['key'],ts=ts,wait=25)
                    async with session.get(info['server'],params=params) as res:
                        res.raise_for_status()
                        data = await res.json(content_type=None)
                    if data.get('failed')==1:
                        ts = data['ts']
                        continue
                    if 'failed' in data:
                        await asyncio.sleep(3)
                        break
                    ts = data['ts']
                    for event in data.get('updates',[]):
                        if event.get('type')!='message_new':
                            continue
                        try:
                            m = event['object']['message']
                            uid,peer = m['from_id'],m['peer_id']
                            if uid<=0 or m.get('out') or m.get('action'):
                                continue
                            text = re.sub(rf'^\[(?:club|public){group}\|[^\]]+\][ ,:]*','',m.get('text',''),flags=re.I)
                            if text:
                                eid = event.get('event_id') or m.get('conversation_message_id') or m['id']
                                await receive('vk',uid,peer,text,peer<2000000000,eid)
                        except Exception as exc:
                            report('Сообщение VK:',exc)
            except Exception as exc:
                report('Long Poll:',exc)
                await asyncio.sleep(5)

    async def worker():
        while True:
            now = int(time.time())
            game.finish(now)
            rows = game.q('SELECT * FROM queue WHERE retry<=? AND tries<8 ORDER BY id LIMIT 10',(now,)).fetchall()
            for r in rows:
                try:
                    await send(r['net'],r['peer'],r['body'],rid=-r['id'])
                except Exception as exc:
                    report('Доставка:',exc)
                    with game.db:
                        game.q('UPDATE queue SET retry=?,tries=tries+1 WHERE id=?',(now+min(600,5*2**r['tries']),r['id']))
                else:
                    with game.db:
                        game.q('DELETE FROM queue WHERE id=?',(r['id'],))
                await asyncio.sleep(.4)
            await asyncio.sleep(1)

    tasks = [asyncio.create_task(fn()) for fn in (worker,vk)]
    tasks.append(asyncio.create_task(dp.start_polling(bot,close_bot_session=False)))
    try:
        done,_ = await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.result()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        await session.close()
        await bot.session.close()
        game.db.close()


if __name__=='__main__':
    asyncio.run(main())
