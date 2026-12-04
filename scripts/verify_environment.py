#!/usr/bin/env python3
"""Read-only environment report. It never installs or modifies software."""
import json, os, platform, shutil, subprocess, sys
from pathlib import Path

def command_version(cmd):
    exe=shutil.which(cmd[0])
    if not exe: return {'available':False,'path':None,'version':None}
    try:
        p=subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        out=(p.stdout+'\n'+p.stderr).strip().splitlines()
        return {'available':p.returncode==0,'path':exe,'version':out[0] if out else f'exit={p.returncode}'}
    except Exception as e: return {'available':False,'path':exe,'version':str(e)}
checks={
 'python': {'available':True,'path':sys.executable,'version':platform.python_version()},
 'java': command_version(['java','-version']),
 'git': command_version(['git','--version']),
 'docker': command_version(['docker','--version']),
 'docker_compose': command_version(['docker','compose','version']),
 'node': command_version(['node','--version']),
 'npm': command_version(['npm','--version']),
 'wsl': command_version(['wsl.exe','--version']),
}
try:
 import pyspark
 checks['pyspark']={'available':True,'version':pyspark.__version__}
except Exception as e: checks['pyspark']={'available':False,'version':None,'detail':str(e)}
try:
 import py4j
 checks['py4j']={'available':True,'version':getattr(py4j,'__version__','unknown')}
except Exception as e: checks['py4j']={'available':False,'version':None,'detail':str(e)}
report={'platform':platform.platform(),'machine':platform.machine(),'processor':platform.processor(),'python_executable':sys.executable,'java_home':os.getenv('JAVA_HOME'),'checks':checks}
print(json.dumps(report,indent=2))
required=['python','java','git']
missing=[k for k in required if not checks[k]['available']]
if missing:
 print('ENVIRONMENT CHECK: PARTIAL — missing required tools: '+', '.join(missing))
 sys.exit(2)
print('ENVIRONMENT CHECK: BASELINE TOOLS AVAILABLE. Review Docker/PySpark/Node separately for the module that needs them.')
