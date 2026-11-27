"""Collect synchronized CPU usage and TCP counters on a Linux cgroup v2 ECS host."""
import argparse
import csv
import json
import subprocess
import time
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('folder', type=Path)
p.add_argument('--seconds', type=int, default=120)
args = p.parse_args()
compose = str(Path(__file__).resolve().with_name('compose'))
ids = subprocess.check_output([compose,'ps','-q'], text=True).split()
if not ids:
    p.error('No running performance containers')
containers = json.loads(subprocess.check_output(['docker','inspect',*ids]))
stats = {}
network = {}
for c in containers:
    service = c['Config']['Labels']['com.docker.compose.service']
    instance = c['Name'].lstrip('/')
    proc = Path('/proc')/str(c['State']['Pid'])
    rel = next(line[3:] for line in (proc/'cgroup').read_text().splitlines() if line.startswith('0::'))
    stats[instance] = Path('/sys/fs/cgroup')/rel.lstrip('/')/'cpu.stat'
    if service in ('app','nginx'):
        network[instance] = proc/'net'
args.folder.mkdir(parents=True, exist_ok=False)
metadata = {}
for name, cmd in [('cpu',['lscpu']),('cores',['nproc']),('ram',['free','-h']),('kernel',['uname','-r']),
                  ('docker',['docker','version','--format','{{.Server.Version}}']),('compose',['docker','compose','version']),
                  ('somaxconn',[compose,'exec','-T','--index','1','app','cat','/proc/sys/net/core/somaxconn'])]:
    metadata[name] = subprocess.check_output(cmd, text=True).strip()
metadata['containers'] = {c['Name']: c['Image'] for c in containers}
metadata['cpu_limits'] = {s: (path.parent/'cpu.max').read_text().strip() for s,path in stats.items()}
(args.folder/'environment.json').write_text(json.dumps(metadata,indent=2))

def tcp(service):
    counters = {}
    for filename, prefix in [('netstat','TcpExt:'), ('snmp','Tcp:')]:
        rows = [line.split()[1:] for line in (network[service]/filename).read_text().splitlines() if line.startswith(prefix)]
        counters.update(dict(zip(*rows)))
    return [counters[k] for k in ('ListenOverflows','ListenDrops','RetransSegs','ActiveOpens')]

with (args.folder/'cpu.csv').open('w', buffering=1) as f, (args.folder/'tcp.csv').open('w',buffering=1) as g:
    cpu, net = csv.writer(f), csv.writer(g)
    cpu.writerow(['epoch_ns','service','usage_usec','nr_throttled'])
    net.writerow(['epoch_ns','service','ListenOverflows','ListenDrops','RetransSegs','ActiveOpens'])
    end = time.monotonic()+args.seconds
    while time.monotonic()<end:
        stamp = time.time_ns()
        for name,path in stats.items():
            values = dict(line.split() for line in path.read_text().splitlines())
            cpu.writerow([stamp,name,values['usage_usec'],values.get('nr_throttled',0)])
        for name in network:
            net.writerow([stamp,name,*tcp(name)])
        time.sleep(.1)
