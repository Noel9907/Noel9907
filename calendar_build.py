"""Build a profile calendar using only the two public profiles."""
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

USERS = ('Noel9907', 'noel-invsto')
QUERY = """query($login:String!, $start:DateTime!, $end:DateTime!) {
  user(login:$login) {
    contributionsCollection(from:$start, to:$end) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def fetch(user, days):
    variables = dict(login=user, start=f'{days[0]}T00:00:00Z', end=f'{days[-1]}T23:59:59Z')
    req = Request('https://api.github.com/graphql',
                  json.dumps(dict(query=QUERY, variables=variables)).encode(),
                  {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                   'Content-Type': 'application/json', 'User-Agent': 'Noel-profile'})
    with urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise RuntimeError(result['errors'])
    weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    counts = {date.fromisoformat(d['date']): d['contributionCount']
              for w in weeks for d in w['contributionDays']}
    if not set(days).issubset(counts):
        raise ValueError('Incomplete calendar for ' + user)
    return [counts[d] for d in days]


def render(days, rows):
    values = [sum(pair) for pair in zip(*rows)]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 290" font-family="Arial,sans-serif" fill="#aab9cb" font-size="13">',
             '<rect width="920" height="290" rx="15" fill="#0d1521"/>',
             f'<text x="24" y="83">Combined activity · {days[0]:%d %b %Y} – {days[-1]:%d %b %Y} UTC</text>']
    for x, label, total in zip((24, 330, 636), ('Personal', 'Work', 'Combined'),
                               (sum(rows[0]), sum(rows[1]), sum(values))):
        parts.append(f'<text x="{x}" y="45" font-size="25" font-weight="bold" fill="#f0f6fc">{label} · {total:,}</text>')
    parts.append('<g transform="translate(0 44)">')
    colors = ['#222f40', '#105747', '#128464', '#25b584', '#73f1b6']
    offset = (days[0].weekday()+1) % 7
    for i, (day, count) in enumerate(zip(days, values)):
        week, weekday = divmod(i+offset, 7)
        x, y = 60+16*week, 76+16*weekday
        if day.day == 1 and week <= 51:
            parts.append(f'<text x="{x}" y="65">{day:%b}</text>')
        if week == 1 and weekday in (1, 3, 5):
            parts.append(f'<text x="20" y="{y+11}">{day:%a}</text>')
        color = colors[sum(count >= n for n in (1, 3, 6, 10))]
        parts.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{color}"><title>{day} · {count}</title></rect>')
    parts.append('<text x="24" y="221">Contributions per day</text>')
    for i, label in enumerate(('0','1–2','3–5','6–9','10+')):
        x = 568+i*68
        parts.append(f'<rect x="{x}" y="210" width="13" height="13" rx="3" fill="{colors[i]}"/><text x="{x+19}" y="221">{label}</text>')
    return '\n'.join(parts+['</g></svg>'])


def main():
    today = datetime.now(timezone.utc).date()
    days = [today-timedelta(days=i) for i in range(365, 0, -1)]
    rows = [fetch(user, days) for user in USERS]
    path = Path('README.md')
    before, rest = path.read_text().split('<!-- calendar -->')
    after = rest.split('<!-- /calendar -->')[1]
    links = ' · '.join(f'**{label}** [@{u}](https://github.com/{u})' for label, u in zip(('Personal', 'Work'), USERS))
    alt = f'{sum(map(sum, rows)):,} combined contributions over 365 days ending {days[-1]}'
    Path('activity.svg').write_text(render(days, rows))
    path.write_text(f'{before}<!-- calendar -->\n{links}\n\n![{alt}](./activity.svg)\n<!-- /calendar -->{after}')


if __name__ == '__main__':
    main()
