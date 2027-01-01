"""Release queue on branch astro-queue of the media repo.
python3 engine/kuyruk.py release REPO OUT 2026-12-25     add a finished day, keep the day before, drop older ones
python3 engine/kuyruk.py next REPO                       print the item due this hour (Turkey time) and lock it, or a reason to stop
python3 engine/kuyruk.py done REPO DATE SLOT URL         mark published (URL may be '-')
python3 engine/kuyruk.py fail REPO DATE SLOT NOTE        mark failed"""
import sys,os,json,shutil,subprocess as sp,tempfile
from datetime import datetime,timedelta,timezone
ME=open(os.path.abspath(__file__)).read();B='astro-queue';TR=timezone(timedelta(hours=3));RAW='https://raw.githubusercontent.com/emrullahkacmaz/running-shorts-media/'
def g(r,*a,ok=False):
    x=sp.run(['git','-C',r,'-c','user.name=Claude','-c','user.email=noreply@anthropic.com',*a],capture_output=True,text=True)
    if x.returncode and not ok:sys.exit(f"git {a[0]}: {x.stderr.strip()[-400:]}")
    return x
def sync(r):
    if g(r,'fetch','--depth','1','origin',f'+refs/heads/{B}:refs/remotes/origin/{B}',ok=True).returncode:return False
    g(r,'checkout','-f','-B',B,f'origin/{B}');return True
def save(r,m):
    g(r,'add','-A');g(r,'commit','-qm',m);g(r,'push','origin',f'HEAD:refs/heads/{B}')
def load(r,d):return json.load(open(f'{r}/{d}/queue.json'))
def put(r,d,q):json.dump(q,open(f'{r}/{d}/queue.json','w'),ensure_ascii=False,indent=1)
def release(r,out,d):
    q=json.load(open(out+'/queue.json'));assert all(i['file'].startswith(d) for i in q)
    have=sync(r);old=g(r,'rev-parse',f'origin/{B}').stdout.strip() if have else ''
    t=tempfile.mkdtemp();keep=(datetime.fromisoformat(d)-timedelta(days=1)).date().isoformat()
    if have and os.path.exists(f'{r}/{d}') and any(i['status'] in('published','posting') for i in load(r,d)):sys.exit('Bu günün yayını başlamış, üzerine yazılmadı')
    if have and os.path.exists(f'{r}/{keep}'):shutil.copytree(f'{r}/{keep}',f'{t}/{keep}')
    g(r,'branch','-D','tmpq',ok=True);g(r,'checkout','--orphan','tmpq');g(r,'rm','-rfq','--cached','.',ok=True)
    for f in os.listdir(r):
        if f!='.git':(shutil.rmtree if os.path.isdir(f'{r}/{f}') else os.remove)(f'{r}/{f}')
    if os.path.exists(f'{t}/{keep}'):shutil.copytree(f'{t}/{keep}',f'{r}/{keep}')
    os.makedirs(f'{r}/{d}')
    for i in q:
        if i['status']=='ready':shutil.copy(f"{out}/{i['slot']:02d}.mp4",f'{r}/{d}')
    open(f'{r}/kuyruk.py','w').write(ME);put(r,d,q);g(r,'add','-A');g(r,'commit','-qm',f'Queue {d}')
    g(r,'push',f'--force-with-lease=refs/heads/{B}:{old}','origin',f'HEAD:refs/heads/{B}')
    g(r,'checkout','-f','-B',B);print('kuyrukta',sum(i['status']=='ready' for i in q),'video:',d)
def nxt(r):
    n=datetime.now(TR);d=n.date().isoformat()
    if not os.path.exists(f'{r}/{d}'):return print('DUR: bugün için kuyruk yok')
    q=load(r,d);i=next((x for x in q if x['slot']==n.hour),None)
    if not i or i['status']!='ready':return print('DUR: bu saatin durumu',i and i['status'])
    u=RAW+g(r,'rev-parse','HEAD').stdout.strip()+'/'+i['file']
    h=sp.run(['curl','-sIL','-o','/dev/null','-w','%{http_code}',u],capture_output=True,text=True).stdout
    if h!='200':return print('DUR: video adresi açılmadı',h,u)
    i['status']='posting';put(r,d,q);save(r,f'Lock {d} {n.hour:02d}')
    print(json.dumps({'date':d,'slot':i['slot'],'video_url':u}));print('CAPTION:');print(i['caption'])
if __name__=='__main__':
    c,r=sys.argv[1:3]
    if c=='release':release(r,*sys.argv[3:5])
    elif not sync(r):sys.exit('DUR: kuyruk dalı yok')
    elif c=='next':nxt(r)
    else:
        d,s,x=sys.argv[3:6];q=load(r,d);i=next(y for y in q if y['slot']==int(s))
        i['status']='published' if c=='done' else 'failed';i['post_url' if c=='done' else 'note']=x;put(r,d,q);save(r,f'{c} {d} {s}');print('kaydedildi')
