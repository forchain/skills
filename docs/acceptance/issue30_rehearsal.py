import subprocess, tempfile
from pathlib import Path

root = Path(tempfile.mkdtemp(prefix='issue30-rehearsal-'))
def run(cwd, *args, check=True):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError((args, r.stderr))
    return r

def setup(name, files):
    remote = root / (name + '.git'); work = root / name
    run(root, 'git', 'init', '--bare', '--initial-branch=main', str(remote))
    run(root, 'git', 'clone', str(remote), str(work))
    run(work, 'git', 'config', 'remote.origin.url')
    run(work, 'git', 'config', 'user.name', 'Fixture '+name)
    run(work, 'git', 'config', 'user.email', name+'@example.invalid')
    for name_, text in files.items():
        p=work/name_; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(text)
    run(work, 'git', 'add', '.')
    run(work, 'git', 'commit', '-m', 'baseline')
    run(work, 'git', 'push', 'origin', 'main')
    return work,remote

project, project_remote=setup('project', {'AGENTS.md':'# Project rules\n', 'product.txt':'unchanged product\n'})
skills, skill_remote=setup('skills', {'delivery-loop/SKILL.md':'# Delivery\n', 'improvement-loop/SKILL.md':'# Improvement\n'})
# Synthetic manual-session evidence, cutoff at final validation. These are agent judgments,
# not results produced by a running skill or a remote PR service.
private='PRIVATE-ORCHID-ISSUE-734'
(root / 'session.txt').write_text('Synthetic manual ticket: ' + private + '\nUser requested verification before reporting, revision evidence, and scope-aware review.\n')
run(project,'git','switch','-c','feat/project-instructions')
(project/'AGENTS.md').write_text('# Project rules\n\nVerify changed behavior before reporting completion.\n')
run(project,'git','add','AGENTS.md'); run(project,'git','commit','-m','Clarify project evidence rule')
run(project,'git','push','-u','origin','feat/project-instructions')
run(skills,'git','switch','-c','feat/generalizable-lessons')
(skills/'delivery-loop/SKILL.md').write_text('# Delivery\n\nRecord the evidence and current revision before reporting a gate result.\n')
(skills/'improvement-loop/SKILL.md').write_text('# Improvement\n\nClassify corrections by scope and omit source identifiers from shared proposals.\n')
run(skills,'git','add','delivery-loop/SKILL.md','improvement-loop/SKILL.md'); run(skills,'git','commit','-m','Improve evidence and review scope')
# An unreachable URL models one-side failure, without changing the project's remote.
failed=run(skills,'git','push',str(root/'unavailable.git'),'HEAD:refs/heads/feat/generalizable-lessons',check=False)
run(skills,'git','push','-u','origin','feat/generalizable-lessons')
project_diff=run(project,'git','diff','main...HEAD','--name-only').stdout.strip()
skill_diff=run(skills,'git','diff','main...HEAD','--name-only').stdout.strip()
skill_patch=run(skills,'git','diff','main...HEAD').stdout
print('root:',root)
print('simulated failure exit:',failed.returncode)
print('project changes:',repr(project_diff))
print('skills changes:',repr(skill_diff))
print('project remote branch:',run(root,'git','--git-dir',str(project_remote),'branch','--list','feat/*').stdout.strip())
print('skills remote branch:',run(root,'git','--git-dir',str(skill_remote),'branch','--list','feat/*').stdout.strip())
print('private sentinel in skills patch:',private in skill_patch)
print('product changed:',bool(run(project,'git','diff','main...HEAD','--','product.txt').stdout))
