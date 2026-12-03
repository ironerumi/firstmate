import os,pathlib,subprocess as sp,time,shutil,json
R=pathlib.Path.cwd();E=pathlib.Path(__file__).parent;V=R/'.c';V.mkdir();h=V/'h';sock=str(V/'s');e=os.environ.copy()
for k in ['FM_ROOT_OVERRIDE','FM_STATE_OVERRIDE','FM_DATA_OVERRIDE','FM_CONFIG_OVERRIDE','FM_PROJECTS_OVERRIDE','FM_HOME','TMUX','FM_TEST_SEAM','FM_PARK_CREW_STATE_BIN']:e.pop(k,None)
def cmd(a,env=e):
 p=sp.run(a,cwd=R,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,timeout=40);return p.returncode,p.stdout
def check(a,env=e):
 rc,out=cmd(a,env);assert rc==0,(a,rc,out);return out
try:
 check(['bash','bin/fm-lab-home.sh','create',str(h)]);wt=h/'copy';check(['git','init','-q','-b','fm/lane',str(wt)]);check(['git','-C',str(wt),'-c','user.name=Lab','-c','user.email=lab@example.invalid','commit','--allow-empty','-qm','Synthetic local guard'])
 (h/'state/lane.meta').write_text(f'window=primary:fm-lane\nbackend=tmux\nendpoint_task_id=lane\nworktree={wt}\nproject={wt}\nkind=ship\nmode=no-mistakes\nharness=claude\nbranch=fm/lane\npr=https://github.com/example/repo/pull/7\n')
 (h/'state/lane.status').write_text('done [at=1]: previous ready report\n');(h/'state/lane.check.sh').touch()
 ce=e.copy()
 for k in ['NO_MISTAKES_GATE','FM_GATE_REFUSE_BYPASS']:ce.pop(k,None)
 check(['tmux','-S',sock,'new-session','-d','-s','primary','-n','fm-lane','-x','100','-y','30','-c',str(R),'-e','FM_HOME='+str(h),'claude'],ce)
 time.sleep(8)
 pane=check(['tmux','-S',sock,'capture-pane','-p','-t','primary:fm-lane'])
 (E/'live-claude-pane.txt').write_text(pane)
 (h/'state/lane.busy-gen').write_text('fixture-generation\n');(h/'state/lane.busy-state').write_text(f'v1 gen=fixture-generation seq=3 state=busy source=claude-hook event=UserPromptSubmit ts={int(time.time())}\n')
 pe=dict(e,FM_HOME=str(h),TMUX=f'{sock},0,0');rc,out=cmd(['bash','bin/fm-park.sh','park','lane'],pe)
 (E/'park-live-agent-refusal.log').write_text('Real installed Claude process; synthetic busy-hook state and old done report. No prompt submitted.\n'+out+'\npark exit='+str(rc)+'\npark record exists='+str((h/'state/lane.review-park').exists())+'\n')
 assert rc!=0 and 'not proven stopped (alive)' in out and not (h/'state/lane.review-park').exists(),(rc,out,pane)
 print(out.strip());print('Live Claude agent refusal PASS')
finally:
 cmd(['tmux','-S',sock,'kill-server']);shutil.rmtree(V)
