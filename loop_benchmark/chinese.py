"""Shows the whole page in Chinese and lists every English text that is left. Fails when there is one. Run it after new texts, before an upload.

python3 chinese.py                          all pages, the parts catalogue, the messages of the server and the texts in the scripts
python3 chinese.py garage learn             only these: lobby race crash garage parts tunnel learn pair, turn for a change of the language
                                       in the middle, narrow for a phone held upright, and lists for the catalogue, the server and the scripts
python3 chinese.py --game FOLDER            the loop_transformer of another branch, with the words of this one
python3 chinese.py --pictures FOLDER        keeps a picture of each page, in a window of a Mac and on a phone held sideways

What is missing goes into loop_transformer/race/zh.json, where the first lines say how. The lessons have files of their own in learn/zh.
Needs Node.js, Playwright and Chromium like scenes.py, and for the pictures a Chinese font.
"""
import ast,json,os,re,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;MINE=HERE.parent/'loop_transformer'

def messages(game):
    """What the server says: the texts of its Python files, with sample values in the gaps. Texts for programs and for the terminal are left out."""
    out=[];quiet=re.compile(r"\\|_|[<>=]|^[a-z]+$|[a-z]\.[a-z]+$|http|\bJSON\b|must be (a boolean|finite)|^[a-z_]+ (is|requires|needs) |Observe |base64|operation or a list|garage operations|^Agent access|loopback|^Port \d|request body|between 1 and|can request inference|Local model|radio acknowledgement|content tokens|true or false$|hexadecimal|such as {")
    skip={'garage_agent.py','agent_client.py','race_launch.py','check_all.py','example_agent.py','learn.py','race_inference.py','radio_model.py','sight.py','builds.py','native.py'}
    files=[f for f in sorted(game.glob('*.py')) if f.name not in skip and not f.name.startswith(('test_','check_')) and re.search(r'^(from|import) .*\b(assembly|arena|garage|parts|circuit|engine|room_paths)\b',f.read_text(),re.M) or f.name in('pit.py','weather.py','statics.py','paint.py')]
    def text(n):
        if isinstance(n,ast.Constant) and isinstance(n.value,str):return n.value
        if isinstance(n,ast.JoinedStr):return ''.join(x.value if isinstance(x,ast.Constant) else '7' if x.format_spec else '{}' for x in n.values)
    for f in files:
        for n in ast.walk(ast.parse(f.read_text())):
            # What a person reads after something failed. The other sentences are met on the pages.
            if isinstance(n,ast.Raise) and isinstance(n.exc,ast.Call) and n.exc.args and (t:=text(n.exc.args[0])) and not quiet.search(t.replace('{}','')) and ' ' in t:out.append([f.name+':'+str(n.lineno),t])
    return out

def book(game):
    """Every name and note of the parts catalogue."""
    from parts import BOOK
    b=BOOK.json();seen={}
    for kind,l,keys in (('part',b['parts'],('name','sub')),('version',b['variants'],('name','note')),('screw',b['fasteners'],('name',)),('adjuster',b['adjusters'],('name',)),('tool',b['tools'],('name',)),('gauge',b['gauges'],('name','tool','effect')),('group',b['groups'],('name',))):
        for x in l:
            for k in keys:
                if x.get(k):seen.setdefault(str(x[k]),kind+' '+str(x.get('id') or x.get('part')))
    try:
        from builds import BUILDS
        for x in (BUILDS.values() if isinstance(BUILDS,dict) else BUILDS):
            for t in texts(x):seen.setdefault(t,'build')
    except (ImportError,AttributeError):pass
    return [[v,k] for k,v in seen.items()]
def texts(x):
    if isinstance(x,str):return [x] if ' ' in x else []
    return [t for k,v in x.items() if k in('name','note','about','costs','cost','why','facts') for t in texts(v)] if isinstance(x,dict) else [t for v in x for t in texts(v)] if isinstance(x,(list,tuple)) else []

def main(args):
    game=MINE
    if '--game' in args:i=args.index('--game');game=Path(args[i+1]).resolve();del args[i:i+2]
    if '--pictures' in args:i=args.index('--pictures')+1;args[i]=str(Path(args[i]).resolve())
    sys.dont_write_bytecode=True;sys.path[:0]=[str(game.parent/'loop_benchmark'),str(game)];os.chdir(game)
    from person import server
    from scenes import staged
    import arena;arena.LiveRoom.grace=1800.
    with tempfile.TemporaryDirectory() as tmp:
        if (game/'learn').is_dir() and game!=MINE:         # another branch gets the lessons of this one
            import learn;both=Path(tmp)/'learn';both.mkdir()
            for f in learn.HERE.iterdir():(both/f.name).symlink_to(f) if f.name!='zh' else None
            (both/'zh').symlink_to(MINE/'learn/zh');learn.HERE=both
        http=server(Path(tmp));usual=staged(http.RequestHandlerClass)
        class Chinese(usual):
            """This branch's words, also for a page that does not know them yet."""
            def do_GET(self):
                name=self.path.split('?')[0].rsplit('/',1)[-1]
                if name not in('words.js','zh.json','race.js'):return super().do_GET()
                body=(MINE/'race'/name if name!='race.js' else game/'race'/name).read_bytes()
                if name=='race.js' and b"import './words.js'" not in body:body=b"import './words.js'\n"+body
                self.send_response(200);self.send_header('Content-Type','application/json' if name.endswith('json') else 'text/javascript; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        from lan import Network
        http.network=Network(http);http.RequestHandlerClass=Chinese
        lists=Path(tmp)/'lists.json';lists.write_text(json.dumps(dict(catalogue=book(game),server=messages(game),race=str(game/'race'))))
        try:return subprocess.run(['node',str(HERE/'chinese.mjs'),f'http://127.0.0.1:{http.server_port}',str(lists),*args]).returncode
        finally:http.network.off();http.shutdown();http.arena.shutdown()
if __name__=='__main__':sys.exit(main(sys.argv[1:]))
