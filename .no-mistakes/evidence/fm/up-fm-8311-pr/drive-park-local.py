import os,pathlib,subprocess as sp,time,json,shutil,ssl,socketserver,threading
R=pathlib.Path.cwd(); E=pathlib.Path(__file__).parent; V=R/'.p'; V.mkdir(exist_ok=True); sock=str(V/'s'); requests=[]; mode='clean'; head=''; children=[]
env=os.environ.copy()
for k in ['FM_ROOT_OVERRIDE','FM_STATE_OVERRIDE','FM_DATA_OVERRIDE','FM_CONFIG_OVERRIDE','FM_PROJECTS_OVERRIDE','FM_HOME','FM_TEST_SEAM','FM_PARK_CONTROL_BIN','FM_PARK_CREW_STATE_BIN','FM_PARK_TEARDOWN_BIN','TMUX']:env.pop(k,None)
def cmd(a,e=None):
 p=sp.run(a,cwd=R,env=e or env,text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=60);return p.returncode,p.stdout
def checked(a,e=None):
 rc,out=cmd(a,e);assert rc==0,(a,rc,out);return out
def tm(*a):return checked(['tmux','-S',sock,*a])
checked(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(V/'key.pem'),'-out',str(V/'cert.pem'),'-days','1','-subj','/CN=fm-lab.invalid','-addext','subjectAltName=DNS:fm-lab.invalid'])
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(V/'cert.pem',V/'key.pem')
class Proxy(socketserver.BaseRequestHandler):
 def handle(self):
  try:
   f=self.request.makefile('rb'); first=f.readline()
   if not first.startswith(b'CONNECT fm-lab.invalid:443 '):raise ValueError('non-lab request refused')
   while f.readline() not in [b'\r\n',b'\n',b'']:pass
   self.request.sendall(b'HTTP/1.1 200 Connection Established\r\n\r\n');s=ctx.wrap_socket(self.request,server_side=True);f=s.makefile('rb');line=f.readline().decode().strip();headers={}
   while True:
    h=f.readline().decode().strip()
    if not h:break
    k,v=h.split(':',1);headers[k.lower()]=v.strip()
   body=f.read(int(headers.get('content-length',0)))
   path=line.split()[1];requests.append(line)
   data=[]
   if path.endswith('/graphql') or path=='/api/graphql':
    old='2026-01-01T00:00:00Z'
    commit={'oid':head,'committedDate':old,'checkSuites':{'nodes':[{'createdAt':old}]},'statusCheckRollup':{'state':'FAILURE' if mode=='ci' else 'SUCCESS','contexts':{'nodes':[{'__typename':'CheckRun','name':'ci','completedAt':old}]}}}
    pr={'state':'OPEN','isDraft':mode=='draft','headRefOid':head,'baseRefName':'main','mergeable':'MERGEABLE','mergeStateStatus':'CLEAN','reviewDecision':'APPROVED','commits':{'nodes':[{'commit':commit}]},'reviewThreads':{'totalCount':0,'nodes':[]},'reviews':{'totalCount':0,'nodes':[]},'comments':{'totalCount':0,'nodes':[],'pageInfo':{'hasNextPage':False,'endCursor':None}}}
    data={'data':{'repository':{'pullRequest':pr}}}
   elif '/branches/' in path and '/rules/branches/' not in path:data={'protected':False}
   b=json.dumps(data).encode();s.sendall(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: '+str(len(b)).encode()+b'\r\n\r\n'+b);s.close()
  except Exception as ex:requests.append('ERROR '+str(ex))
class Server(socketserver.ThreadingTCPServer):allow_reuse_address=True;daemon_threads=False
server=Server(('127.0.0.1',0),Proxy);thread=threading.Thread(target=server.serve_forever);thread.start()
results=[]
def world(name):
 h=V/name;checked(['bash','bin/fm-lab-home.sh','create',str(h)])
 wt=h/'copy';checked(['git','init','-q','-b','fm/lane',str(wt)])
 checked(['git','-C',str(wt),'-c','user.name=Lab','-c','user.email=lab@example.invalid','commit','-q','--allow-empty','-m','Synthetic local work'])
 global head;head=checked(['git','-C',str(wt),'rev-parse','HEAD']).strip()
 state=h/'state';(h/'config/github-hosts').write_text('fm-lab.invalid\n');(h/'gh').mkdir()
 (state/'lane.meta').write_text(f'window=fm-lab-park:fm-lane\nbackend=tmux\nendpoint_task_id=lane\nworktree={wt}\nproject={wt}\nkind=ship\nmode=no-mistakes\nharness=claude\nbranch=fm/lane\npr=https://fm-lab.invalid/example/repo/pull/7\n')
 (state/'lane.status').write_text('done [at=1]: PR ready for review\n');(state/'lane.check.sh').write_text('#!/bin/sh\nexit 0\n');(state/'lane.check.sh').chmod(0o755)
 e=dict(env,FM_HOME=str(h),TMUX=f'{sock},0,0',HTTPS_PROXY=f'http://127.0.0.1:{server.server_address[1]}',HTTP_PROXY=f'http://127.0.0.1:{server.server_address[1]}',NO_PROXY='',SSL_CERT_FILE=str(V/'cert.pem'),GH_CONFIG_DIR=str(h/'gh'),GH_ENTERPRISE_TOKEN='disposable-local-emulator-token',FM_PARK_QUIET_SECS='0')
 return h,e
def drive(name,action='park',mut=None,want=True):
 global mode;mode='clean';h,e=world(name);state=h/'state'
 if mut:mut(h)
 rc,out=cmd(['bash','bin/fm-park.sh',action,'lane'] if action!='tick' else ['bash','bin/fm-park.sh','tick'],e)
 record=state/'lane.review-park'
 if action=='tick':
  deadline=time.time()+45
  while time.time()<deadline and not list(state.glob('.review-park-report-*')):time.sleep(.2)
  rc2,report=cmd(['bash','bin/fm-park.sh','tick'],e);out+='\nCOMPLETED ACTION REPORT:\n'+report
  assert rc2==0,(rc2,report)
  time.sleep(.5)
 text=out+'\n--- park record ---\n'+(record.read_text() if record.exists() else '(absent)')+'\n--- final status ---\n'+(state/'lane.status').read_text()
 (E/(name+'.log')).write_text(text)
 if want:assert rc==0 and record.exists() and 'pending=' not in record.read_text() and 'agent stopped' in text,(name,rc,text)
 else:assert rc!=0 and not record.exists(),(name,rc,text)
 results.append({'name':name,'result':'pass','exit':rc});print(name,'PASS',flush=True);shutil.rmtree(h)
def stale(h):
 s=h/'state';(s/'lane.busy-gen').write_text('old\n');(s/'lane.busy-state').write_text(f'v1 gen=old seq=3 state=busy source=claude-hook event=UserPromptSubmit ts={int(time.time())}\n')
def automatic(h):(h/'config/park-on-review').touch()
def unread(h):(h/'state/lane.inbox').mkdir();(h/'state/lane.inbox/001.msg').write_text('schema=fm-task-inbox.v1\n--\nPlease follow up\n')
def draft(h):
 global mode;mode='draft'
def ci(h):
 global mode;mode='ci'
try:
 tm('new-session','-d','-s','fm-lab-park','-n','fm-lane','-x','100','-y','30','-c',str(R),'/bin/bash --noprofile --norc')
 # A real shell endpoint holds no agent; no tmux or lifecycle stubs.
 time.sleep(1)
 drive('park-stopped')
 drive('park-stale-busy-refusal',mut=stale,want=False)
 drive('park-automatic',action='tick',mut=automatic)
 drive('park-unread-refusal',mut=unread,want=False)
 drive('park-unfinished-refusal',mut=lambda h:(h/'state/lane.status').write_text('working [at=2]: unfinished\n'),want=False)
 drive('park-draft-refusal',mut=draft,want=False)
 drive('park-ci-refusal',mut=ci,want=False)
 drive('park-dirty-refusal',mut=lambda h:(h/'copy/uncommitted').write_text('work'),want=False)
finally:
 cmd(['tmux','-S',sock,'kill-server']);server.shutdown();server.server_close();thread.join()
 (E/'park-requests.log').write_text('\n'.join(requests)+'\n');(E/'park-results.json').write_text(json.dumps(results,indent=2));shutil.rmtree(V)
