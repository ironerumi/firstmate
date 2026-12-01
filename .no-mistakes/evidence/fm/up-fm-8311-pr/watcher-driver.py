import os, subprocess as sp, pathlib as p, time, signal, json, shutil, hashlib
R=p.Path.cwd(); E=p.Path('~/.no-mistakes/evidence/01M8RJT92Y7W62G4FHVCAMQ96M'); E.mkdir(parents=True,exist_ok=True)
L=R/'.l'; assert not L.exists(); log=[]; results=[]; children=[]
env=os.environ.copy()
for k in ['HERDR_ENV','HERDR_PANE_ID','HERDR_TAB_ID','HERDR_WORKSPACE_ID','HERDR_SOCKET_PATH','HERDR_SESSION','FM_BACKEND','FM_ROOT_OVERRIDE','FM_STATE_OVERRIDE','FM_CONFIG_OVERRIDE','FM_DATA_OVERRIDE','FM_PROJECTS_OVERRIDE','FM_GATE_REFUSE_BYPASS','TMUX','TMUX_PANE']: env.pop(k,None)
def run(args,**kw):
 return sp.run(args,env=kw.pop('env',env),text=True,capture_output=True,timeout=kw.pop('timeout',30),**kw)
def tm(*args):
 c=run(['tmux','-L','fm-lab',*args]);
 if c.returncode: raise RuntimeError(c.stderr)
 return c.stdout
try:
 c=run(['bash','bin/fm-lab-home.sh','create',str(L)]); assert c.returncode==0,c.stderr
 (L/'tmux').mkdir(); env['TMUX_TMPDIR']=str(L/'tmux'); env['FM_HOME']=str(L)
 tm('new-session','-d','-s','primary','-n','fm-done','-x','100','-y','30','-c',str(R),'bash --noprofile --norc')
 env['TMUX']=tm('display-message','-p','-t','primary:fm-done','#{socket_path},#{pid},0').strip()
 env['TMUX_PANE']=tm('display-message','-p','-t','primary:fm-done','#{pane_id}').strip()
 tm('send-keys','-t','primary:fm-done',"printf '\\033[2J\\033[HFinished synthetic task; awaiting review\\n'",'Enter');time.sleep(1)
 log.append('Real tmux worker endpoint: '+tm('display-message','-p','-t','primary:fm-done','#{window_width}x#{window_height}, command=#{pane_current_command}').strip())
 # All scenarios use production watcher, crew-state, backend and process classifier. Only home records are synthetic.
 for route,modes in [('foreground',['on','off','unread','notdone']),('away',['on','off','unread']),('retained',['on','off','unread'])]:
  for mode in modes:
   H=L/(route+'-'+mode); c=run(['bash','bin/fm-lab-home.sh','create',str(H)]);assert c.returncode==0,c.stderr
   S=H/'state'; C=H/'config'; ev=env.copy();ev['FM_HOME']=str(H)
   ev.update(FM_BACKEND='tmux',FM_POLL='1',FM_SIGNAL_GRACE='1',FM_CHECK_INTERVAL='999999',FM_HEARTBEAT='999999',FM_SECONDMATE_LIVENESS_SECS='99999999',FM_STALE_ESCALATE_SECS='1',FM_WEDGE_ALARM_EXEC='discard')
   if mode!='off': (C/'done-stale-silent').touch()
   (S/'done.meta').write_text('window=primary:fm-done\nendpoint_task_id=done\nbackend=tmux\nkind=ship\nharness=claude\n')
   (S/'done.status').write_text('done [at=1]: synthetic task ready for PR, no PR yet\n'+('blocked [at=2]: later design question\n' if mode=='notdone' else ''))
   if mode=='unread':
    (S/'done.inbox').mkdir();(S/'done.inbox/001.msg').write_text('schema=fm-task-inbox.v1\n--\nReview follow-up\n')
   c=run(['bash','-c','. bin/fm-wake-lib.sh; fm_wake_status_mark_current "$FM_HOME/state" "$FM_HOME/state/done.status"'],env=ev);assert c.returncode==0,c.stderr
   if route=='away': (S/'.afk').write_text(str(int(time.time()))+'\n')
   if route=='retained':
    key=run(['bash','-c','. bin/fm-watch-key-lib.sh; window_key primary:fm-done'],env=ev).stdout.strip()
    cap=tm('capture-pane','-p','-t','primary:fm-done','-S','-40').rstrip('\n')
    digest=hashlib.md5(cap.encode()).hexdigest()
    for prefix,value in [('.hash-',digest),('.stale-',digest),('.count-','1'),('.stale-since-',str(int(time.time())-500)),('.wedge-escalations-','2')]: (S/(prefix+key)).write_text(value)
   out=E/(route+'-'+mode+'.log')
   with out.open('w') as f:
    proc=sp.Popen(['bash','bin/fm-watch.sh'],env=ev,stdout=f,stderr=sp.STDOUT,start_new_session=True);children.append(proc)
    deadline=time.time()+30; primed=route=='retained'
    while time.time()<deadline and proc.poll() is None:
     hashes=list(S.glob('.hash-*'))
     if route=='retained' and hashes and not primed:
      # Simulate persisted wedge state from an earlier watcher invocation.
      key=hashes[0].name[len('.hash-'):]
      (S/('.stale-'+key)).write_text(hashes[0].read_text());(S/('.stale-since-'+key)).write_text(str(int(time.time())-500)+'\n');(S/('.wedge-escalations-'+key)).write_text('2\n');primed=True
     triage=(S/'.watch-triage.log').read_text() if (S/'.watch-triage.log').exists() else ''
     if mode=='on' and triage.count('absorbed stale (done with no unread instruction')>=3 and (route!='retained' or primed): break
     time.sleep(.15)
    running=proc.poll() is None
    if running: os.killpg(proc.pid,signal.SIGTERM)
    try: rc=proc.wait(timeout=12)
    except sp.TimeoutExpired:
     os.killpg(proc.pid,signal.SIGKILL);rc=proc.wait();raise RuntimeError('watcher required SIGKILL')
   output=out.read_text(); queue=(S/'.wake-queue').read_text() if (S/'.wake-queue').exists() else ''
   triage=(S/'.watch-triage.log').read_text() if (S/'.watch-triage.log').exists() else ''
   if mode=='on':
    ok=running and not queue and 'absorbed stale (done with no unread instruction' in triage and not list(S.glob('.stale-since-*'))
   else: ok=not running and rc==0 and 'stale: primary:fm-done' in output and '\tstale\t' in queue and (mode!='unread' or (S/'done.inbox/001.msg').exists())
   detail=f'{route}/{mode}: '+('PASS' if ok else 'FAIL')+f'; watcher exit={rc}; stale queue rows={queue.count(chr(9)+"stale"+chr(9))}; instruction retained={mode!="unread" or (S/"done.inbox/001.msg").exists()}'
   log.append('persisted markers: '+json.dumps({x.name:x.read_text()[:500] for x in S.glob('.*') if x.is_file()}))
   log.extend([detail,'watcher output: '+output.strip(),'triage: '+ '\n'.join(triage.strip().splitlines()[-4:]),'durable wake queue: '+queue.strip()]);results.append(dict(route=route,mode=mode,ok=ok))
   out.write_text(detail+'\n'+output+'\n'+triage+'\n'+queue)
 # Verify shared stopped-agent proof against a genuinely bare shell, without process mocks.
 H=L/'control';run(['bash','bin/fm-lab-home.sh','create',str(H)]);(H/'state/done.meta').write_text('window=primary:fm-done\nendpoint_task_id=done\nbackend=tmux\nkind=ship\nharness=claude\nworktree='+str(R)+'\nproject='+str(R)+'\n')
 ev=env.copy();ev['FM_HOME']=str(H);ev['FM_BACKEND']='tmux'
 for i in range(2):
  c=run(['bash','bin/fm-control.sh','done','exit'],env=ev); text=c.stdout+c.stderr;ok=c.returncode==0 and 'already-stopped' in text
  log.append('real bare-shell control exit '+str(i+1)+': '+str(c.returncode)+' '+text.strip());results.append(dict(route='control',mode=str(i+1),ok=ok))
 log.append('Endpoint after idempotent exits: '+tm('display-message','-p','-t','primary:fm-done','#{pane_current_command}').strip())
finally:
 for proc in children:
  if proc.poll() is None:
   os.killpg(proc.pid,signal.SIGTERM)
   try:proc.wait(timeout=10)
   except sp.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
 if L.exists():
  c=run(['tmux','-L','fm-lab','kill-server']);log.append('private tmux server teardown exit='+str(c.returncode));shutil.rmtree(L)
 (E/'live-transcript.log').write_text('\n'.join(log).replace(str(R),'<worktree>')+'\n')
 (E/'live-results.json').write_text(json.dumps(results,indent=2)+'\n')
print('\n'.join(x for x in log if 'PASS' in x or 'FAIL' in x or 'exit ' in x or 'teardown' in x))
assert results and all(r['ok'] for r in results)
