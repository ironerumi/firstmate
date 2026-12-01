import os, subprocess as sp, pathlib as p, time, signal, json, shutil, ssl, http.server, threading, copy
R=p.Path.cwd(); E=p.Path('~/.no-mistakes/evidence/01M8RJT92Y7W62G4FHVCAMQ96M');L=R/'.l';assert not L.exists();logs=[];results=[];requests=[];server=None;thread=None
env=os.environ.copy()
for k in ['HERDR_ENV','HERDR_PANE_ID','HERDR_TAB_ID','HERDR_WORKSPACE_ID','HERDR_SOCKET_PATH','HERDR_SESSION','FM_BACKEND','FM_ROOT_OVERRIDE','FM_STATE_OVERRIDE','FM_CONFIG_OVERRIDE','FM_DATA_OVERRIDE','FM_PROJECTS_OVERRIDE','FM_GATE_REFUSE_BYPASS','TMUX','TMUX_PANE','GH_TOKEN','GITHUB_TOKEN','GITHUB_ENTERPRISE_TOKEN']:env.pop(k,None)
def run(args,**kw):return sp.run(args,env=kw.pop('env',env),text=True,capture_output=True,timeout=kw.pop('timeout',60),**kw)
def tm(*args):
 c=run(['tmux','-L','fm-lab',*args]);assert c.returncode==0,c.stderr;return c.stdout
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self):
  body=self.rfile.read(int(self.headers.get('Content-Length',0)))
  requests.append(self.command+' '+self.path)
  if self.path.endswith('/graphql'):
   data={'data':{'repository':{'pullRequest':copy.deepcopy(pr)}}}
  elif '/branches/' in self.path and '/rules/' not in self.path:data={'protected':False}
  elif '/rules/branches/' in self.path:data=[]
  else:
   self.send_error(404);return
  data=json.dumps(data).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 do_GET=reply
 do_POST=reply
try:
 assert run(['bash','bin/fm-lab-home.sh','create',str(L)]).returncode==0
 (L/'tmux').mkdir();env.update(TMUX_TMPDIR=str(L/'tmux'),FM_HOME=str(L),FM_BACKEND='tmux')
 # Genuine harness launch, no prompts, no trust answers, no credentials edits.
 clean=['env','-u','NO_MISTAKES_GATE','-u','FM_GATE_REFUSE_BYPASS','-u','FM_ROOT_OVERRIDE','-u','FM_STATE_OVERRIDE','-u','FM_DATA_OVERRIDE','-u','FM_CONFIG_OVERRIDE','-u','FM_PROJECTS_OVERRIDE']
 c=run(clean+['tmux','-L','fm-lab','new-session','-d','-s','primary','-n','fm-alive','-x','100','-y','30','-c',str(R),'-e','FM_HOME='+str(L),'claude']);assert c.returncode==0,c.stderr
 env['TMUX']=tm('display-message','-p','-t','primary:fm-alive','#{socket_path},#{pid},0').strip()
 tm('new-window','-t','primary','-n','fm-done','-c',str(R),'bash --noprofile --norc');time.sleep(1)
 (L/'gh').mkdir();env.update(GH_CONFIG_DIR=str(L/'gh'),GH_ENTERPRISE_TOKEN='synthetic-lab-token',GH_PROMPT_DISABLED='1')
 c=run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(L/'key.pem'),'-out',str(L/'cert.pem'),'-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost']);assert c.returncode==0,c.stderr
 server=http.server.HTTPServer(('127.0.0.1',0),Handler);ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(L/'cert.pem',L/'key.pem');server.socket=ctx.wrap_socket(server.socket,server_side=True)
 thread=threading.Thread(target=server.serve_forever);thread.start();env.update(GH_HOST='localhost:'+str(server.server_port),SSL_CERT_FILE=str(L/'cert.pem'))
 project=L/'project';assert run(['git','init','-q','-b','main',str(project)]).returncode==0
 assert run(['git','-C',str(project),'-c','user.name=Lab','-c','user.email=lab@example.invalid','commit','-q','--allow-empty','-m','synthetic']).returncode==0
 head=run(['git','-C',str(project),'rev-parse','HEAD']).stdout.strip();assert run(['git','-C',str(project),'checkout','-q','--detach']).returncode==0
 stamp='2026-01-01T00:00:00Z'
 base={'state':'OPEN','isDraft':False,'headRefOid':head,'baseRefName':'main','mergeable':'MERGEABLE','mergeStateStatus':'BLOCKED','reviewDecision':'REVIEW_REQUIRED','commits':{'nodes':[{'commit':{'oid':head,'committedDate':stamp,'checkSuites':{'nodes':[{'createdAt':stamp}]},'statusCheckRollup':{'state':'SUCCESS','contexts':{'nodes':[{'__typename':'CheckRun','name':'ci','completedAt':stamp}]}}}}]},'reviewThreads':{'totalCount':0,'nodes':[]},'reviews':{'totalCount':1,'nodes':[{'author':{'login':'coderabbitai','__typename':'Bot'},'state':'COMMENTED','body':'lgtm','submittedAt':stamp,'updatedAt':stamp,'commit':{'oid':head}}]},'comments':{'totalCount':0,'nodes':[],'pageInfo':{'hasNextPage':False,'endCursor':None}}}
 for case in ['stopped-ready','unread','job-wait','unfinished','dirty','checks-fail','head-mismatch','no-pr','live-unproven','missing-endpoint','stale-busy']:
  H=L/case;assert run(['bash','bin/fm-lab-home.sh','create',str(H)]).returncode==0
  S=H/'state';ev=env.copy();ev['FM_HOME']=str(H);pr=copy.deepcopy(base)
  id='alive' if case=='live-unproven' else 'done'
  endpoint='primary:fm-'+id
  if case=='missing-endpoint':endpoint='primary:fm-gone';id='gone'
  url='' if case=='no-pr' else 'https://github.com/example/repo/pull/7'
  meta=f'window={endpoint}\nendpoint_task_id={id}\nbackend=tmux\nkind=ship\nharness=claude\nworktree={project}\nproject={project}\npr={url}\nbranch=main\n'
  (S/(id+'.meta')).write_text(meta);(S/(id+'.check.sh')).write_text('#!/bin/sh\nexit 0\n');(S/(id+'.status')).write_text('done [at=1]: synthetic PR ready for review\n')
  if case=='unread':(S/(id+'.inbox')).mkdir();(S/(id+'.inbox/001.msg')).write_text('schema=fm-task-inbox.v1\n--\nplease respond\n')
  if case=='job-wait':(S/(id+'.status')).write_text('paused [wait=job] [at=2]: own running job\n')
  if case=='unfinished':(S/(id+'.status')).write_text('working [at=2]: unfinished work\n')
  if case=='dirty':(project/'uncommitted').write_text('must retain\n')
  if case=='checks-fail':pr['commits']['nodes'][0]['commit']['statusCheckRollup']['state']='FAILURE'
  if case=='head-mismatch':pr['headRefOid']='0'*39+'2';pr['commits']['nodes'][0]['commit']['oid']=pr['headRefOid'];pr['reviews']['nodes'][0]['commit']['oid']=pr['headRefOid']
  if case=='stale-busy':
   (S/(id+'.busy-gen')).write_text('labgen\n');(S/(id+'.busy-state')).write_text(f'v1 gen=labgen seq=1 state=busy source=claude-hook event=UserPromptSubmit ts={int(time.time())}\n')
  crew=run(['bash','bin/fm-crew-state.sh',id],env=ev,timeout=25)
  c=run(['bash','bin/fm-park.sh','park',id],env=ev,timeout=40)
  text=c.stdout+c.stderr;rec=S/(id+'.review-park');expected={'unread':'steering inbox','job-wait':'own running job','unfinished':'not finished','dirty':'uncommitted changes','checks-fail':'CI is failure','head-mismatch':'PR head','no-pr':'no PR','live-unproven':'not proven stopped','missing-endpoint':'not proven stopped','stale-busy':'not finished'}
  if case=='stopped-ready':ok=c.returncode==0 and 'parked done:' in text and rec.exists() and 'pending=' not in rec.read_text() and 'parked on review' in (S/(id+'.status')).read_text()
  else:ok=c.returncode!=0 and expected[case] in text and not rec.exists()
  if case=='dirty':ok=ok and (project/'uncommitted').read_text()=='must retain\n';(project/'uncommitted').unlink()
  if case=='unread':ok=ok and (S/(id+'.inbox/001.msg')).exists()
  if case=='live-unproven':logs.append('Actual Claude endpoint command: '+tm('display-message','-p','-t',endpoint,'#{pane_current_command}').strip())
  record=f'{case}: '+('PASS' if ok else 'FAIL')+f'; exit={c.returncode}\ncrew state: '+crew.stdout.strip()+'\n'+text
  if rec.exists():record+='\nPersisted park record:\n'+rec.read_text()+'\nStatus log:\n'+(S/(id+'.status')).read_text()
  logs.append(record.replace(str(R),'<worktree>'));results.append({'case':case,'ok':ok});print(logs[-1].splitlines()[0],flush=True)
finally:
 if server:server.shutdown();server.server_close()
 if thread:thread.join()
 if L.exists():
  c=run(['tmux','-L','fm-lab','kill-server']);logs.append('private tmux server teardown exit='+str(c.returncode));shutil.rmtree(L)
 (E/'park-live-transcript.log').write_text('\n\n'.join(logs)+'\n\nReal gh SDK requests to localhost HTTPS emulator:\n'+'\n'.join(requests)+'\n')
 (E/'park-live-results.json').write_text(json.dumps(results,indent=2)+'\n')
assert results and all(x['ok'] for x in results)
