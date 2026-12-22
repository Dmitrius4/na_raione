"""Read only literal game tables from the existing bot.py. Never import the old bot."""
import ast
from pathlib import Path


def read_tables():
    tree = ast.parse(Path(__file__).with_name('bot.py').read_text(encoding='utf-8-sig'))
    tables = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        target = node.targets[0] if isinstance(node, ast.Assign) else node.target
        if not isinstance(target, ast.Name):
            continue
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, TypeError):
            continue
        if isinstance(value, (list, tuple, dict)):
            tables[target.id] = value
    return tables


def require(ok, msg):
    if not ok:
        raise ValueError('Каталог: ' + msg)


def ranks(rows):
    if isinstance(rows, dict):
        rows = list(rows.items())
    result = []
    for pair in rows:
        if isinstance(pair, dict):
            pair = list(pair.values())
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return []
        a, b = pair
        if isinstance(a, str):
            a, b = b, a
        if not isinstance(a, int) or not isinstance(b, str):
            return []
        result.append((a, b))
    return sorted(result)


def extract():
    tables = read_tables()
    areas = tables['DISTRICTS']
    require(len(set(areas)) == 20, 'ожидалось 20 районов')
    good = tables['SUCCESS_TASKS']
    sides = list(good)
    require(len(sides) == 2 and 'cop' in sides, 'неизвестные стороны')
    other = next(s for s in sides if s != 'cop')
    bad = None
    levels = {}
    for key, value in tables.items():
        if isinstance(value, dict) and all(s in value for s in sides):
            if all(isinstance(value[s], (list, tuple, dict)) for s in sides):
                if all(len(value[s]) == 30 for s in sides):
                    bad = value
                if all(len(value[s]) == 10 for s in sides):
                    for s in sides:
                        if rows := ranks(value[s]):
                            levels[s] = rows
        if len(value) == 10 and (rows := ranks(value)):
            if any(word in key.lower() for word in ('police','cop','law')):
                levels['cop'] = rows
            elif any(word in key.lower() for word in ('band','crime','criminal','gang','thief',other.lower())):
                levels[other] = rows
    require(bad is not None, 'не найдена таблица провалов 30+30')
    for s in sides:
        for table, size in ((good,49), (bad,30)):
            require(len(table[s]) == size, f'{s}: ожидалось {size} заданий, найдено {len(table[s])}')
            for text, points in table[s]:
                require(isinstance(text,str) and isinstance(points,int), 'формат задания')
        require(s in levels, 'не распознаны звания '+s+'; таблицы: '+', '.join(tables))
        limits = [n for n,_ in levels[s]]
        require(limits[0] == 0 and len(set(limits)) == 10, 'пороги званий '+s)
    return areas, good, bad, levels, other


AREAS, SUCCESS, FAIL, LEVELS, BAND = extract()
if __name__ == '__main__':
    print('Каталог проверен: 158 заданий, 20 районов, 20 званий')
