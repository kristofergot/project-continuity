"""Local continuity store. No network, shell commands or transcript access."""
import argparse, datetime, hashlib, json, os, re, sqlite3, stat, sys, time, unicodedata, uuid
from pathlib import Path

ROOT = Path.home() / '.codex' / 'project-continuity'
FIELDS = set('goal steps plan decisions constraints done stage percent basis checks issues changes next approvals operations'.split())
OP = set('id environment action expected status external verification'.split())
TRANSITIONS = {'intent': {'running','unknown','verified','failed'},
               'running': {'unknown','verified','failed'}, 'unknown': {'running','verified','failed'}}
SECRET = re.compile(r'(?i)(?:session[_-]?id|pwd|passwd|auth|sid|access[_-]?key|signature|pin)\s*[:=]|eyJ[\w-]+\.[\w-]+\.[\w-]+|password|парол|bearer|authorization|cookie|credentials|private.key|secret|api.?key|token|токен|ключ\s*[:=]|://[^ ]*[@?#]|[\w.+-]+@[\w.-]+\.\w+|(?:sk-|ghp_|github_pat_|AKIA)\S{6,}|[A-Za-z0-9+=_-]{44,}|(?:\+?\d[\s()-]*){11,}')
SCHEMA = """
CREATE TABLE project(id TEXT PRIMARY KEY,name TEXT,root TEXT UNIQUE,rev INTEGER,facts TEXT);
CREATE TABLE task(id TEXT PRIMARY KEY,p TEXT REFERENCES project,name TEXT,owner TEXT,gen INTEGER,rev INTEGER,closed INTEGER);
CREATE TABLE chat(id TEXT PRIMARY KEY,t TEXT REFERENCES task,session TEXT,copy TEXT,seen INTEGER);
CREATE TABLE point(t TEXT REFERENCES task,n INTEGER,stamp INTEGER,author TEXT,reason TEXT,body TEXT,digest TEXT,PRIMARY KEY(t,n));
CREATE INDEX dates ON point(stamp);
CREATE INDEX projects ON task(p);
CREATE TABLE transfer(t TEXT PRIMARY KEY REFERENCES task,dest TEXT,n INTEGER,gen INTEGER,expires INTEGER);
CREATE TABLE pending(chat TEXT PRIMARY KEY,stamp INTEGER);
PRAGMA user_version=1;
"""
def require(ok, msg='invalid input'):
    if not ok:
        raise ValueError(msg)

def pack(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',',':'))

def clean(v, limit=2000):
    require(isinstance(v,str) and v.strip() and len(v.encode()) <= limit and
            all(c.isprintable() for c in v) and not SECRET.search(unicodedata.normalize('NFKC',v)),
            'unsafe or oversized field')
    return v

def ident(v):
    require(isinstance(v,str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,128}',v))
    require(not re.search(r'(?i)^(?:sk-|ghp_|github_pat_|AKIA|eyJ)|password|bearer|cookie|secret|token',v))
    return v

def uid():
    return str(uuid.uuid4())

def checksum(*parts):
    return hashlib.sha256(pack(parts).encode()).hexdigest()

def safe(path, directory=False):
    s=path.lstat()
    require(s.st_uid==os.getuid() and not s.st_mode & 0o077 and
            (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1),
            'unsafe storage permissions')

def open_store(create):
    require(not any((p/'.git').exists() for p in (ROOT,*ROOT.parents)), 'Git storage refused')
    if create:
        ROOT.mkdir(mode=0o700,exist_ok=True)
    safe(ROOT,True)
    path=ROOT/'state.sqlite3'
    for f in ROOT.iterdir():
        safe(f)
    db=sqlite3.connect(path.as_uri()+('?mode=rwc' if create else '?mode=rw'),uri=True,
                       timeout=2,isolation_level=None)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('PRAGMA trusted_schema=OFF')
    version=db.execute('PRAGMA user_version').fetchone()[0]
    if create and not version:
        db.executescript('BEGIN IMMEDIATE;'+SCHEMA+'COMMIT;')
    require(db.execute('PRAGMA user_version').fetchone()[0]==1,'schema mismatch')
    return db

def readpoint(db,t,n):
    row=db.execute('SELECT * FROM point WHERE t=? AND n=?',(t,n)).fetchone()
    require(row and checksum(*tuple(row)[:-1])==row['digest'],'damaged checkpoint')
    return json.loads(row['body'])

def validate(s,old):
    require(set(s)<=FIELDS and {'goal','stage','next','percent','basis'}<=set(s))
    for k,v in s.items():
        if k=='percent':
            require(type(v)==int and 0<=v<=100)
        elif k!='operations':
            clean(v)
    require(not old or s['goal']==old['goal'],'goal immutable')
    ops=s.get('operations',{})
    before=old.get('operations',{})
    require(isinstance(ops,dict) and set(before)<=set(ops))
    for key,o in ops.items():
        require(isinstance(o,dict) and set(o)==OP and clean(key,80)==o['id'])
        for v in o.values():
            clean(v,240)
        prev=before.get(key)
        if not prev:
            require(o['status']=='intent','record intent first')
        elif o!=prev:
            require(all(o[k]==prev[k] for k in ('id','environment','action','expected')))
            require(o['status'] in TRANSITIONS.get(prev['status'],set()),'invalid operation transition')
        if o['status']=='verified':
            require(o['verification']!='-')
    require(len(pack(s).encode())<=32768,'snapshot too large')
    card={k:s[k] for k in ('goal','stage','percent','basis','constraints','next','approvals') if k in s}
    card['open']=[k for k,o in ops.items() if o['status'] not in ('verified','failed')]
    require(len(pack(card).encode())<=4096,'shorten card without dropping blockers')
    return card

def save(db,t,n,c,reason,s,old):
    card=validate(s,old)
    if s==old:
        db.execute('DELETE FROM pending WHERE chat=?',(c,))
        return {'rev':n,'unchanged':True}
    values=(t,n+1,int(time.time()),c,clean(reason,180),pack(s))
    db.execute('INSERT INTO point VALUES(?,?,?,?,?,?,?)',values+(checksum(*values),))
    db.execute('UPDATE task SET rev=? WHERE id=?',(n+1,t))
    require(readpoint(db,t,n+1)==s)
    db.execute('DELETE FROM pending WHERE chat=?',(c,))
    return {'rev':n+1,'open':card['open']}

def run(db,a,x,c):
    q=db.execute
    now=int(time.time())
    session=ident(os.getenv('CODEX_SESSION_ID') or c)
    if a=='project':
        p=uid()
        q('INSERT INTO project VALUES(?,?,?,1,?)',(p,clean(x['name'],160),clean(x['root']),clean(x['facts'])))
        return {'project':p,'project_rev':1}
    if a=='lookup':
        return [dict(r) for r in q('SELECT id,name,rev FROM project WHERE root=?',(clean(x['root']),))]
    if a=='list':
        return [dict(r) for r in q('SELECT id,name,rev FROM task WHERE p=? AND (closed IS NULL OR closed>?) LIMIT 30',(x['project'],now-90*86400))]
    if a=='start':
        t=uid()
        q('INSERT INTO task VALUES(?,?,?,?,1,0,NULL)',(t,x['project'],clean(x['name'],160),c))
        q('INSERT INTO chat VALUES(?,?,?,?,0)',(c,t,session,clean(x['copy'])))
        return dict(save(db,t,0,c,'start',x['state'],{}),task=t,gen=1)
    if a=='accept':
        r=q('SELECT * FROM transfer WHERE dest=? AND t=? AND expires>?',(c,x['task'],now)).fetchone()
        require(r,'no valid transfer')
        require(q('UPDATE task SET owner=?,gen=gen+1 WHERE id=? AND rev=? AND gen=?',
                  (c,r['t'],r['n'],r['gen'])).rowcount,'stale transfer')
        require(r['n']==q('SELECT max(n) FROM point WHERE t=?',(r['t'],)).fetchone()[0],'damaged checkpoint')
        readpoint(db,r['t'],r['n'])
        q('INSERT INTO chat VALUES(?,?,?,?,?)',(c,r['t'],session,clean(x['copy']),r['n']))
        q('DELETE FROM transfer WHERE t=?',(r['t'],))
        return {'gen':r['gen']+1,'rev':r['n']}
    row=q('SELECT task.*,chat.copy FROM chat JOIN task ON chat.t=task.id WHERE chat.id=?',(c,)).fetchone()
    require(row and row['owner']==c,'no active binding')
    t,n,g=row['id'],row['rev'],row['gen']
    if a=='history':
        term=unicodedata.normalize('NFC',x.get('query','')).casefold()
        hits=[]
        for item in q('SELECT n,reason,stamp,body FROM point WHERE t=? AND n<? ORDER BY n DESC',(t,x.get('before',n+1))):
            if term in unicodedata.normalize('NFC',item['reason']+' '+item['body']).casefold():
                hits.append(dict(list(dict(item).items())[:3]))
                if len(hits)==5: break
        return hits
    if a=='read' and 'rev' in x:
        return readpoint(db,t,x['rev'])
    require(n==q('SELECT max(n) FROM point WHERE t=?',(t,)).fetchone()[0],'damaged checkpoint')
    s=readpoint(db,t,n)
    if a=='read':
        return s
    if a=='resume':
        return dict(task=t,project=row['p'],copy=row['copy'],rev=n,gen=g,closed=row['closed'],
                    pending=bool(q('SELECT 1 FROM pending WHERE chat=?',(c,)).fetchone()),
                    card=validate(s,s))
    if a=='facts':
        return dict(q('SELECT * FROM project WHERE id=?',(row['p'],)).fetchone())
    require((x['task'],x['rev'],x['gen'])==(t,n,g),'stale writer')
    if a=='offer':
        require(not q('SELECT 1 FROM pending WHERE chat=?',(c,)).fetchone())
        dest=ident(x['dest'])
        require(dest!=c and not q('SELECT 1 FROM chat WHERE id=?',(dest,)).fetchone())
        q('INSERT OR REPLACE INTO transfer VALUES(?,?,?,?,?)',(t,dest,n,g,now+600))
        return {'expires_in':600}
    if a=='cancel':
        q('DELETE FROM transfer WHERE t=?',(t,))
        return {'cancelled':True}
    if a=='update-project':
        require(q('UPDATE project SET facts=?,rev=rev+1 WHERE id=? AND rev=?',
                  (clean(x['facts']),row['p'],x['project_rev'])).rowcount,'stale project')
        return {'project_rev':x['project_rev']+1}
    if a=='mark':
        q('DELETE FROM transfer WHERE t=?',(t,))
        q('INSERT OR REPLACE INTO pending VALUES(?,?)',(c,now))
        return {'pending':True}
    if a=='save':
        require(not row['closed'] and isinstance(x['patch'],dict))
        new=dict(s,**x['patch'])
        if 'operations' in x['patch']:
            new['operations']={**s.get('operations',{}),**x['patch']['operations']}
        return save(db,t,n,c,x['reason'],new,s)
    if a=='close':
        require(not validate(s,s)['open'] and s['percent']==100)
        q('UPDATE task SET closed=? WHERE id=?',(now,t))
        return {'closed':True}
    raise ValueError()

def backup(db,manual=False):
    # Do not use the day's only automatic backup slot for an empty project.
    if not manual and not db.execute('SELECT 1 FROM point LIMIT 1').fetchone():
        return
    day=datetime.datetime.utcnow().date().isoformat()
    target=ROOT/('manual-'+uid()+'.db' if manual else 'daily-'+day+'.db')
    if target.exists():
        safe(target)
        return
    tmp=ROOT/(uid()+'.tmp')
    copy=sqlite3.connect(tmp)
    try:
        db.backup(copy)
        require(copy.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
        copy.row_factory=sqlite3.Row
        for t,n in copy.execute('SELECT id,rev FROM task'):
            readpoint(copy,t,n)
        copy.close()
        os.replace(tmp,target)
    finally:
        copy.close()
        tmp.unlink(missing_ok=True)

def event(db,x,c):
    # Only a verified thread ID can select a task. Never infer it from cwd.
    if x.get('thread_id')!=c and not (
            'thread_id' not in x and x.get('session_id')==c and str(uuid.UUID(c))==c):
        return {}
    if x.get('session_id') not in (None,c):
        return {}
    kind=x.get('hook_event_name')
    if kind not in ('SessionStart','UserPromptSubmit','PreCompact','PostCompact','Stop'):
        return {}
    if kind=='UserPromptSubmit' and x.get('prompt','').strip().casefold() not in (
            'продолжи','продолжаем','пауза','сохрани состояние','resume','pause','save progress'):
        return {}
    card=run(db,'resume',{},c)
    if kind in ('PreCompact','Stop'):
        return {'systemMessage':'Есть несохранённый этап. Проверьте состояние.'} if card['pending'] else {}
    msg='project-continuity: проверь привязку и актуальность. '
    if kind=='PostCompact':
        return {}
    if kind=='SessionStart' and x.get('source')=='compact':
        msg+=pack(card)
    else:
        msg+='Вызови resume для '+card['task']
    return {'hookSpecificOutput':{'hookEventName':kind,'additionalContext':msg}}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices='project lookup list start resume read history facts update-project save mark close offer cancel accept backup hook'.split())
    a=parser.parse_args().action
    os.umask(0o077)
    db=None
    committed=False
    try:
        if a=='hook' and not (ROOT/'state.sqlite3').exists():
            print('{}')
            return
        raw=sys.stdin.buffer.read(65537)
        require(len(raw)<=65536)
        x=json.loads(raw or b'{}')
        require(isinstance(x,dict))
        if a=='hook' and 'thread_id' not in x:
            c=ident(x['session_id'])
            require(str(uuid.UUID(c))==c and os.getenv('CODEX_THREAD_ID',c)==c)
        else:
            c=ident(os.environ['CODEX_THREAD_ID'])
        if a=='hook' and x.get('hook_event_name')=='UserPromptSubmit' and x.get('prompt','').strip().casefold() not in ('продолжи','продолжаем','пауза','сохрани состояние','resume','pause','save progress'):
            print('{}')
            return
        db=open_store(a=='project')
        if a=='hook':
            db.execute('BEGIN')
            print(pack(event(db,x,c)))
            return
        write=a not in ('lookup','list','resume','history','read','facts','backup')
        for attempt in range(2):
            try:
                db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                break
            except sqlite3.OperationalError:
                if attempt: raise
        result=run(db,a,x,c) if a!='backup' else {'backup':True}
        db.commit()
        committed=True
        if write or a=='backup':
            backup(db,a=='backup')
            if len(list(ROOT.glob('daily-*.db')))>7 or (ROOT/'state.sqlite3').stat().st_size>50*1024**2:
                print('Review retention; nothing deleted',file=sys.stderr)
        print(pack(result))
    except Exception as e:
        if a=='hook':
            print('{}')
            return
        msg='committed; verify with resume, backup failed' if committed else (
            str(e) if type(e)==ValueError and e.args and e.args[0] in
            ('no active binding','damaged checkpoint','unsafe or oversized field','stale writer','stale project','stale transfer','schema mismatch','unsafe storage permissions','Git storage refused') else
            'check input, binding, permissions and database integrity')
        print(msg,file=sys.stderr)
        sys.exit(1)
    finally:
        if db is not None:
            db.close()

if __name__=='__main__':
    main()
