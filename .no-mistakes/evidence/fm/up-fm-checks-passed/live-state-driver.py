import os, sqlite3, subprocess, pathlib
root=pathlib.Path.cwd(); env=os.environ.copy(); env.update(FM_HOME=str(root/'.test-live/home'),NM_HOME=str(root/'.test-live/nm'))
for status,want in [('completed','done'),('checks_passed','done'),('handed_off','done'),('ci_monitor_interrupted','unknown')]:
    with sqlite3.connect(root/'.test-live/nm/state.sqlite') as db:
        db.execute('update runs set status=? where repo_id=?',(status,'lab'))
    print(f'\n=== synthetic stored run status={status}; expected crew state={want} (author intent) ===',flush=True)
    for args in [['no-mistakes','axi'],['no-mistakes','axi','status','--run','01M10000000000000000000000'],['no-mistakes','runs']]:
        r=subprocess.run(args,cwd=root/'.test-live/project',env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        print('$ '+' '.join(args)+'\n'+r.stdout,flush=True); assert r.returncode==0
    args=['bin/fm-crew-state.sh','released']; r=subprocess.run(args,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print('$ '+' '.join(args)+'\n'+r.stdout,flush=True)
    assert r.returncode==0 and r.stdout.startswith('state: '+want+' ·'),r.stdout
    if status in ('checks_passed','handed_off'):
        assert 'checks green: PR ready for review' in r.stdout
print('\nLive local state scenarios passed.',flush=True)
