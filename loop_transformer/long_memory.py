"""Local race journal and bounded, lossy prompt compaction."""
import re
import time
import sqlite3
from pathlib import Path
from contextlib import closing
from collections import Counter
from room_paths import database_path
from chat_input import text_messages

DB=Path(__file__).with_name('.cache')/'race-history.sqlite3'
def terms(s):
    return set(re.findall(r'[a-z0-9]{3,}|[\u4e00-\u9fff]',s.lower()))

def compact(messages, tokenizer, budget=1460):
    """Rank chunks of older turns against the latest request and keep recent text verbatim."""
    turns=text_messages(messages)
    blocks=[]
    total=0
    for role,text in turns:
        ids=tokenizer.encode(text,add_special_tokens=False).ids
        total+=len(ids)
        if total>1_048_576:
            raise ValueError("History exceeds 1,048,576 content tokens")
        blocks.extend((role,ids[i:i+128]) for i in range(0,len(ids),128))
    if total+len(turns)*5<budget:
        return messages,total
    query=terms(turns[-1][1][-1024:])
    docs=[terms(tokenizer.decode(chunk))&query for _,chunk in blocks]
    counts=Counter(t for doc in docs for t in doc)
    rank=sorted(range(len(blocks)),key=lambda i:(
        blocks[i][0] in ('system','developer') and i<2 or i>=len(blocks)-4,
        sum(1/counts[t] for t in docs[i]), i),reverse=True)
    selected=[]
    for i in rank:
        size=len(blocks[i][1])+6
        if size<=budget:
            selected.append(i)
            budget-=size
    packed=[dict(role=blocks[i][0],content=tokenizer.decode(blocks[i][1])) for i in sorted(selected)]
    if not packed or packed[-1]['role']!='user':
        packed.append(dict(role='user',content=turns[-1][1][-16:]))
    return packed,total

class Journal:
    def __init__(self,path=None):
        path=database_path(DB) if path is None else Path(path)
        self.path=path
        path.parent.mkdir(exist_ok=True,parents=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS journal(owner TEXT,race TEXT,kind TEXT,place TEXT,body TEXT,ts INTEGER DEFAULT(CAST(strftime('%s','now') AS INTEGER)))")
            db.execute('CREATE INDEX IF NOT EXISTS owner_entries ON journal(owner)')
            db.execute('CREATE INDEX IF NOT EXISTS personal ON journal(owner,race)')
        path.chmod(0o600)
    def add(self,owner,race,kind,place,text):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('INSERT INTO journal(owner,race,kind,place,body,ts) VALUES(?,?,?,?,?,?)',(owner,race,kind,place,text[:1500],int(time.time())))
            db.commit()
    def read(self,owner,limit=100,offset=0):
        with closing(sqlite3.connect(self.path)) as db:
            return [dict(zip(('race','kind','place','text','ts'),x)) for x in db.execute(
             'SELECT race,kind,place,body,ts FROM journal WHERE owner=? ORDER BY rowid DESC LIMIT ? OFFSET ?',(owner,limit,offset))]
    def recall(self,owner,race,query):
        records=self.read(owner,500)
        keywords=terms(query)
        rows=[x for x in records if x['kind'] in ('manager','incident','result','driver') and x['race']!=race]
        rows.sort(key=lambda x:len(keywords&terms(x['text']))+.3*(x['kind']=='incident'),reverse=True)
        return ' | '.join(x['place']+' '+x['kind']+' '+x['text'][:100] for x in rows[:3])
    def caution(self,owner):
        with closing(sqlite3.connect(self.path)) as db:
            return {x[0] for x in db.execute("SELECT DISTINCT place FROM journal WHERE owner=? AND kind='incident'",(owner,))}
