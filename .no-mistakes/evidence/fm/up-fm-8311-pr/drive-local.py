import os, pathlib, subprocess as sp, time, hashlib, json, shutil
ROOT=pathlib.Path.cwd(); E=pathlib.Path(__file__).parent; V=ROOT/'.v'; V.mkdir(exist_ok=True)
sock=str(V/'s'); base=os.environ.copy()
for k in ['FM_ROOT_OVERRIDE','FM_STATE_OVERRIDE','FM_DATA_OVERRIDE','FM_CONFIG_OVERRIDE','FM_PROJECTS_OVERRIDE','FM_HOME','TMUX','FM_CREW_STATE_BIN','FM_TEST_SEAM']: base.pop(k,None)
results=[]; children=[]
def cmd(args,env=None):
 p=sp.run(args,cwd=ROOT,env=env or base,text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=30)
 return p.returncode,p.stdout
def tm(*args):
 rc,out=cmd(['tmux','-S',sock,*args]); assert rc==0,(args,out); return out

def prime(home):
 script='. bin/fm-classify-lib.sh; f="$FM_HOME/state/done.status"; printf "v2\\t%s\\t%s@%s" "$(status_observed_signature "$f")" "$(wc -c < "$f" | tr -d "[:space:]")" "$(_fm_open_decisions_file_ident "$f")"'
 rc,out=cmd(['bash','-c',script],dict(base,FM_HOME=str(home))); assert rc==0,out
 (home/'state/.seen-done_status').write_text(out)
def run(route,mode,change=None):
 name='-'.join(filter(None,[route,mode,change])); home=V/name
 rc,out=cmd(['bash','bin/fm-lab-home.sh','create',str(home)]); assert rc==0,out
 state=home/'state'; config=home/'config'
 env=dict(base,FM_HOME=str(home),TMUX=f'{sock},0,0',FM_POLL='1',FM_SIGNAL_GRACE='1',FM_CHECK_INTERVAL='999999',FM_HEARTBEAT='999999',FM_STALE_ESCALATE_SECS='240',FM_SECONDMATE_LIVENESS_SECS='99999999')
 (state/'done.meta').write_text('window=fm-lab-local:fm-done\nbackend=tmux\nkind=ship\nharness=claude\nendpoint_task_id=done\n')
 (state/'done.status').write_text('done [at=1]: synthetic ready-for-pr report, no PR yet\n')
 if mode=='notdone': (state/'done.status').write_text('done [at=1]: ready\nworking [at=2]: addressing follow-up\n')
 prime(home)
 if mode!='off': (config/'done-stale-silent').touch()
 if mode=='unread':
  (state/'done.inbox').mkdir(); (state/'done.inbox/001.msg').write_text('schema=fm-task-inbox.v1\n--\nPlease address review\n')
 key='fm-lab-local_fm-done'
 rc,key=cmd(['bash','-c','. bin/fm-watch-key-lib.sh; window_key fm-lab-local:fm-done']); assert rc==0,key
 key=key.strip()
 pane=tm('capture-pane','-p','-t','fm-lab-local:fm-done','-S','-40').rstrip('\n')
 digest=hashlib.md5(pane.encode()).hexdigest()
 (state/f'.hash-{key}').write_text(digest); (state/f'.count-{key}').write_text('1\n')
 if route=='away': (state/'.afk').write_text(str(int(time.time()))+'\n')
 if route=='retained':
  (state/f'.stale-{key}').write_text(digest); (state/f'.stale-since-{key}').write_text(str(int(time.time())-500)+'\n'); (state/f'.wedge-escalations-{key}').write_text('2\n')
 logfile=E/(name+'.log'); out=logfile.open('w'); p=sp.Popen(['bash','bin/fm-watch.sh'],cwd=ROOT,env=env,stdout=out,stderr=sp.STDOUT); children.append(p)
 silent=state/f'.done-stale-silent-{key}'
 deadline=time.time()+35
 if mode=='on':
  while not silent.exists() and p.poll() is None and time.time()<deadline: time.sleep(.1)
  assert silent.exists(),(name,'did not absorb',logfile.read_text())
  time.sleep(2)
  assert p.poll() is None,(name,'exited while silent',logfile.read_text())
  assert not (state/'.wake-queue').exists() or not (state/'.wake-queue').stat().st_size,(name,'queued while silent')
  assert not (state/f'.stale-since-{key}').exists(),(name,'timer retained')
  if change:
   if change=='flag': (config/'done-stale-silent').unlink()
   elif change=='status': (state/'done.status').write_text('done [at=1]: ready\nworking [at=2]: follow-up\n'); prime(home)
   else:
    (state/'done.inbox').mkdir(); (state/'done.inbox/001.msg').write_text('schema=fm-task-inbox.v1\n--\nPlease address review\n')
  else: p.terminate()
 if mode!='on' or change:
  p.wait(timeout=35); out.flush(); text=logfile.read_text()
  assert p.returncode==0,(name,p.returncode,text)
  assert 'stale: fm-lab-local:fm-done' in text,(name,'missing stale',text)
  assert (state/'.wake-queue').stat().st_size,(name,'missing queued stale')
  if change: assert not silent.exists(),(name,'silent marker retained')
  if mode=='unread' or change=='inbox': assert (state/'done.inbox/001.msg').exists(),name
 else: p.wait(timeout=15)
 out.close(); children.remove(p)
 with logfile.open('a') as f:
  f.write('\n--- persisted triage ---\n'+((state/'.watch-triage.log').read_text() if (state/'.watch-triage.log').exists() else '(none)'))
  f.write('\n--- durable wake queue ---\n'+((state/'.wake-queue').read_text() if (state/'.wake-queue').exists() else '(empty)'))
  f.write('\n--- outcome ---\n'+('silent across completed polls; no wake; timer cleared' if mode=='on' and not change else 'stale wake emitted and durably queued')+'\n')
 results.append(dict(name=name,result='pass',exit=p.returncode)); print(name,'PASS',flush=True)
 shutil.rmtree(home)
try:
 tm('new-session','-d','-s','fm-lab-local','-n','fm-done','-x','100','-y','30','-c',str(ROOT),'/bin/bash --noprofile --norc')
 tm('set-option','-t','fm-lab-local','automatic-rename','off'); time.sleep(.5)
 (E/'pane.txt').write_text(tm('capture-pane','-p','-t','fm-lab-local:fm-done'))
 for route in ['foreground','away','retained']:
  for mode in ['on','off','unread']: run(route,mode)
 run('foreground','notdone')
 for route in ['foreground','away','retained']:
  for change in ['flag','status','inbox']: run(route,'on',change)
finally:
 for p in children:
  if p.poll() is None: p.terminate()
  try:p.wait(timeout=15)
  except sp.TimeoutExpired:p.kill(); p.wait()
 cmd(['tmux','-S',sock,'kill-server'])
 (E/'local-results.json').write_text(json.dumps(results,indent=2))
 shutil.rmtree(V)
