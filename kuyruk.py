"""Gol Sineması yayın kuyruğu: running-shorts-media reposu, gol-queue dalı. Sıra bozulmaz, kaçan saat bir sonrakine kayar.
python3 engine/kuyruk.py release REPO GUN.json OUT   hazır videoları kuyruğun sonuna ekle, yayınlananların dosyasını sil
python3 engine/kuyruk.py next REPO                   sıradaki golü kilitle ve yazdır, ya da DUR nedeni
python3 engine/kuyruk.py done REPO NO URL | fail REPO NO NOT | durum REPO | yeniden REPO
Bağlantı hatasında (erişim anahtarı/oturum) fail golü atlamaz, sırada bırakır. yeniden: başarısız golleri sıraya geri koyar."""
import sys,os,re,json,shutil,subprocess as sp,tempfile
from datetime import datetime,timedelta,timezone
ME=open(os.path.abspath(__file__)).read();B='gol-queue';TR=timezone(timedelta(hours=3));RAW='https://raw.githubusercontent.com/emrullahkacmaz/running-shorts-media/'
BAG=re.compile(r'anahtar|belirte[cç]|token|oturum|session|ba[gğ]l[aıi]|password|şifre|deneme s[uü]r|trial',re.I)
def g(r,*a,ok=False):
    x=sp.run(['git','-C',r,'-c','user.name=Claude','-c','user.email=noreply@anthropic.com',*a],capture_output=True,text=True)
    if x.returncode and not ok:sys.exit(f"git {a[0]}: {x.stderr.strip()[-400:]}")
    return x
def sync(r):
    if g(r,'fetch','--depth','1','origin',f'+refs/heads/{B}:refs/remotes/origin/{B}',ok=True).returncode:return False
    g(r,'checkout','-f','-B',B,f'origin/{B}');return True
def load(r):return json.load(open(f'{r}/kuyruk.json'))
def put(r,q):json.dump(q,open(f'{r}/kuyruk.json','w'),ensure_ascii=False,indent=1)
def save(r,m):g(r,'add','-A');g(r,'commit','-qm',m);g(r,'push','origin',f'HEAD:refs/heads/{B}')
def release(r,gun,out):
    sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from gol import aciklama
    G=json.load(open(gun))['goller'];have=sync(r);old=g(r,'rev-parse',f'origin/{B}').stdout.strip() if have else '';q=load(r) if have else [];t=tempfile.mkdtemp()
    var={i['no'] for i in q};n=0
    for i in q:
        if i['status'] in('ready','posting','failed') and os.path.exists(f"{r}/{i['file']}"):shutil.copy(f"{r}/{i['file']}",t)
    for x in sorted(G,key=lambda x:x['no']):
        f=f"{out}/{x['slot']:02d}.mp4"
        if x['no'] in var or not os.path.exists(f):continue
        shutil.copy(f,f"{t}/{x['no']:04d}.mp4");q.append(dict(no=x['no'],id=x['id'],file=f"{x['no']:04d}.mp4",status='ready',caption=aciklama(x)));n+=1
    q.sort(key=lambda i:i['no']);g(r,'branch','-D','tmpq',ok=True);g(r,'checkout','--orphan','tmpq');g(r,'rm','-rfq','--cached','.',ok=True)
    for f in os.listdir(r):
        if f!='.git':(shutil.rmtree if os.path.isdir(f'{r}/{f}') else os.remove)(f'{r}/{f}')
    for f in os.listdir(t):shutil.copy(f'{t}/{f}',r)
    open(f'{r}/kuyruk.py','w').write(ME);put(r,q);g(r,'add','-A');g(r,'commit','-qm',f'Queue +{n}');g(r,'push',f'--force-with-lease=refs/heads/{B}:{old}','origin',f'HEAD:refs/heads/{B}');g(r,'checkout','-f','-B',B)
    print('eklendi',n,'| bekleyen',sum(i['status']=='ready' for i in q))
def nxt(r):
    q=load(r);n=datetime.now(TR);son=[i['at'] for i in q if i.get('at')]
    if son and n-datetime.fromisoformat(max(son))<timedelta(minutes=45):return print('DUR: bu saatin golü zaten işlendi')
    i=next((x for x in q if x['status']=='ready'),None)
    if not i:return print('DUR: kuyruk boş')
    u=RAW+g(r,'rev-parse','HEAD').stdout.strip()+'/'+i['file'];h=sp.run(['curl','-sIL','-o','/dev/null','-w','%{http_code}',u],capture_output=True,text=True).stdout
    if h!='200':return print('DUR: video adresi açılmadı',h,u)
    i['status']='posting';i['at']=n.isoformat(timespec='seconds');put(r,q);save(r,f"Lock {i['no']}");print(json.dumps({'no':i['no'],'video_url':u}));print('CAPTION:');print(i['caption'])
if __name__=='__main__':
    c,r=sys.argv[1:3]
    if c=='release':release(r,*sys.argv[3:5])
    elif not sync(r):sys.exit('DUR: kuyruk dalı yok')
    elif c=='next':nxt(r)
    elif c=='durum':
        q=load(r);print({s:sum(i['status']==s for i in q) for s in('ready','posting','published','failed')},'son no',max((i['no'] for i in q),default=0));[print(i['no'],i['status'],i.get('note') or i.get('post_url','')) for i in q if i['status'] in('posting','failed') or i.get('note')]
    elif c=='yeniden':
        q=load(r);n=0
        for i in q:
            if i['status']=='failed' and os.path.exists(f"{r}/{i['file']}"):i['status']='ready';i.pop('note',None);n+=1
        put(r,q);save(r,f'Requeue {n}');print('sıraya geri alındı',n)
    else:
        no,x=int(sys.argv[3]),sys.argv[4];q=load(r);i=next(y for y in q if y['no']==no);i['status']='published' if c=='done' else 'ready' if BAG.search(x) else 'failed';i.pop('note',None);i['post_url' if c=='done' else 'note']=x;put(r,q);save(r,f'{c} {no}');print('kaydedildi')
