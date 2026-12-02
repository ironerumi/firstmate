import subprocess, os, time, pathlib, tempfile, signal, json, shutil, sys
root = pathlib.Path.cwd()
evidence = pathlib.Path('~/.no-mistakes/evidence/01M8VWRTZFEX1W31VD5W3HF6WJ')
scratch = pathlib.Path(tempfile.mkdtemp(prefix='.runtime-validation-', dir=root))
results=[]
env=os.environ.copy(); env['FM_LINT_INTERNAL']='1'
lint=str(root/'bin/fm-lint.sh')
def run(name, payload, limit, deadline, expected):
    rss=scratch/(name+'.rss'); pidfile=scratch/(name+'.pids')
    payload='import os, pathlib; pathlib.Path('+repr(str(pidfile))+').write_text(str(os.getpid())); '+payload
    cmd=['/usr/bin/perl','-e','setpgrp(0,0) or die $!; exec @ARGV or die $!', 'bash',lint,'--internal-timed',str(deadline),'1','bash',lint,'--internal-root',str(rss),'resident',str(limit),sys.executable,'-u','-c',payload]
    started=time.monotonic()
    p=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        out,err=p.communicate(timeout=12)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL); out,err=p.communicate(); raise
    elapsed=time.monotonic()-started
    # The watchdog and payload use separate groups: explicitly confirm the known payload is gone.
    pid=int(pidfile.read_text()) if pidfile.exists() else None
    alive=False
    if pid:
        try: os.kill(pid,0); alive=True
        except ProcessLookupError: pass
    record={'name':name,'command':cmd,'exit':p.returncode,'elapsed_seconds':round(elapsed,3),'stdout':out,'stderr':err,'memory_record':rss.read_text() if rss.exists() else '', 'payload_still_alive':alive}
    results.append(record)
    print(json.dumps(record),flush=True)
    assert p.returncode==expected,(name,p.returncode,expected)
    assert not alive,(name,'payload survived')
    if expected==98:
        assert 'exceeded the per-root limit' in err
        assert int(record['memory_record'].split('=')[1]) > limit
    if expected==124: assert elapsed<7
    if expected==0: assert 'completed within envelope' in out
try:
    run('below-limit-completes',"import time; x=bytearray(4*1024*1024); time.sleep(1); print('completed within envelope')",131072,5,0)
    for i in range(3):
        run('memory-breach-'+str(i+1),"import time; x=bytearray(96*1024*1024); print('populated 96 MiB',flush=True); time.sleep(8)",40960,5,98)
    run('term-resistant-deadline',"import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); print('waiting despite TERM',flush=True); time.sleep(30)",131072,1,124)
finally:
    (evidence/'runtime-results.json').write_text(json.dumps(results,indent=2)+'\n')
    shutil.rmtree(scratch)
