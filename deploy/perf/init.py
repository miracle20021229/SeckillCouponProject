"""Prepare the service ECS for private-network load tests. Does not start containers."""
import ipaddress
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
if len(sys.argv) != 2:
    sys.exit('Usage: python3 perf/init.py SERVICE_PRIVATE_IPV4')
ip = ipaddress.IPv4Address(sys.argv[1])
if not any(ip in ipaddress.ip_network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
    sys.exit('Use the service ECS private address shown in the console')
assigned = subprocess.check_output(['ip','-o','-4','addr','show'], text=True)
if str(ip) not in [field.split('/')[0] for line in assigned.splitlines() for field in line.split() if '/' in field]:
    sys.exit('Address is not assigned to this ECS')
subprocess.run([sys.executable, str(root/'scripts/init-env.py')], check=True)
config = root/'env/docker.env'
lines = config.read_text().splitlines()
bindings = {'WEB_BIND_ADDRESS': str(ip), 'APP_BIND_ADDRESS': '127.0.0.1'}
for key,val in bindings.items():
    lines = [line for line in lines if not line.startswith(key+'=')]
    lines.append(key+'='+val)
temporary = config.with_suffix('.tmp-'+str(os.getpid()))
os.umask(0o077)
with temporary.open('x') as out:
    out.write('\n'.join(lines)+'\n')
os.replace(temporary, config)
print('Cloud private-network bindings prepared.')
