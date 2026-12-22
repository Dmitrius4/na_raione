"""Offline checks only: no tokens, network or persistent player records."""
import time
from unittest.mock import patch
from game_v2 import Game, AREAS, MENU, CHOICE

g = Game(':memory:')
seq = 0

def play(net, text, uid=987654321, peer=None):
    global seq
    seq += 1
    return g.handle(net,uid,peer or uid,text,peer is None,str(seq))

assert play('tg','/start')
assert play('tg','Феникс')[1] == CHOICE
assert play('tg','👮 Полиция')[1] == MENU
assert play('vk','Начать')
assert 'занят' in play('vk','фЕникс')[0]
assert play('vk','Север')[1] == CHOICE
assert play('vk','🦹 Бандиты')[1] == MENU
assert '987654321' not in play('vk','📁 Профиль')[0]
assert 'Феникс' in play('vk','Топ')[0]
assert 'Север' in play('tg','/top')[0]
assert 'нельзя' in play('vk','/cop')[0]
assert play('tg','привет',peer=-100) is None
assert play('vk','привет',peer=2000000001) is None
with patch('game_v2.random.choice',return_value=AREAS[0]):
    play('tg','/work',peer=-100)
    play('vk','💼 Работать')
    assert 'уже' in play('vk','Работать')[0]
assert g.one('SELECT sum(draws) FROM players')[0]==2
assert g.one('SELECT count(*) FROM queue')[0]==2
with patch('game_v2.random.random',return_value=0):
    g.finish(int(time.time())+99999999)
    g.finish(int(time.time())+99999999)
assert g.one('SELECT count(*) FROM players WHERE due=0 AND xp>0')[0]==2
assert g.one('SELECT count(*) FROM queue')[0]==4
g.db.close()
print('V2: тесты регистрации, рейтинга, стычки и заданий пройдены')
