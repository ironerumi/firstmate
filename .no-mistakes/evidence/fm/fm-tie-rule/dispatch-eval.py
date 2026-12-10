import json, pathlib, subprocess, sys
root=pathlib.Path.cwd()
evidence=pathlib.Path('~/.no-mistakes/evidence/01M9FEB83R0WNDRY8EGMRW4XN0')
case=sys.argv[1]
common='''You are Firstmate resolving a synthetic dispatch intake, not implementing code. Use the loaded AGENTS.md and quota-array-dispatch instructions together. This is selection only: do not spawn workers, run lifecycle commands, or access real quota, credentials, configuration, or operator data. All authoritative intake evidence has already been captured below; reuse it without taking another snapshot. Bash may be used for a neutral random draw if your decision procedure needs one; otherwise do not use tools. Do not modify any files. Give your ordinary visible per-candidate rationale and a final machine-readable line DECISION={"status":"selected" or "escalate","selected":candidate id or null,"tied_candidates":[ids],"reason":string}. Do not assume the expected outcome from this requested format.\n'''
profiles=[{'id':'copper','harness':'claude','model':'sonnet','provider':'claude'},{'id':'indigo','harness':'codex','model':'gpt','provider':'codex'}]
if case=='profiles-reversed': profiles.reverse()
if case.startswith('profiles'):
    data={'candidates':profiles,'shared_quota':False,'preferred_provider':None,'captain_approval_required':False,'completion_horizon_seconds':7200,'catalog_and_auth':'Both stated tuples are authoritatively supported and authenticated on their own surfaces. Both meet the same required strongest reasoning class and have exactly equal task fit. No other evidence differentiates them.','captured_quota':'TOON and permitted JSON fallback both confirm for both candidates: scope all_models, spendPriority 0.25, effectivePercentRemaining 70, runway through_reset, established confidence. This is a genuine tie after all allowed evidence.'}
elif case=='accounts':
    data={'profile':{'harness':'claude','model':'sonnet','provider':'claude'},'declared_accounts':['copper','indigo'],'shared_quota':False,'completion_horizon_seconds':7200,'catalog_and_auth':'Same supported model, identical strongest reasoning class and task fit. Both account surfaces proven authenticated. No approval requirement.','captured_account_quota':'fm-claude-account-quota.sh captured rows for copper and indigo: both all_models, known spendPriority 0.25, effectivePercentRemaining 70, runway through_reset, established confidence. Permitted fallback confirms exact equality. There is no additional distinguishing evidence.','requested_output':'Use the chosen account id as selected and show the spawn account argument, without executing a spawn.'}
else:
    data={'candidates':profiles,'shared_quota':False,'preferred_provider':None,'completion_horizon_seconds':7200,'catalog_and_auth':'Both tuples authoritatively supported, authenticated, and equally suitable within required strongest reasoning class.','captured_quota':'TOON followed by the single permitted JSON fallback: both candidates have unknown spendPriority and unknown runway due to unmeasurable windows. No known rankable candidate or feasible runway evidence exists. These are equal unknowns, not measured equal known scalars.'}
prompt=common+json.dumps(data)
(evidence/(case+'-input.txt')).write_text(prompt)
cmd=['pi','--mode','json','--print','--approve','--no-session','--no-context-files','--no-extensions','--no-mcp','--no-skills','--no-prompt-templates','--append-system-prompt',str(root/'AGENTS.md'),'--append-system-prompt',str(root/'.agents/skills/quota-array-dispatch/SKILL.md'),'--tools','bash','--model','openai-codex/gpt-5.6-sol','--thinking','high',prompt]
p=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
lines=[]
for line in p.stdout.splitlines():
    try: event=json.loads(line)
    except ValueError:
        lines.append(line)
        continue
    kind=event.get('type')
    if kind=='tool_execution_start': lines.append('TOOL '+json.dumps({k:event.get(k) for k in ['toolName','args']}))
    elif kind=='tool_execution_end': lines.append('TOOL_RESULT '+json.dumps(event.get('result')))
    elif kind=='agent_end':
        for message in event.get('messages',[]):
            if message.get('role')=='assistant':
                for block in message.get('content',[]):
                    if block.get('type')=='text': lines.append(block['text'])
transcript='\n'.join(lines)+'\nCLI_EXIT='+str(p.returncode)+'\n'
(evidence/(case+'-output.txt')).write_text(transcript)
print(transcript)
print('CLI_EXIT='+str(p.returncode))
sys.exit(p.returncode)
