import os
import subprocess

def candidate_hosts(host='auto'):
    if host and host.strip().lower() != 'auto':
        return [host.strip()]
    result = ['127.0.0.1']
    try:
        release = open('/proc/sys/kernel/osrelease', encoding='utf-8').read().lower()
        if 'microsoft' in release or os.environ.get('WSL_DISTRO_NAME'):
            route = subprocess.run(['ip', '-4', 'route', 'show', 'default'], capture_output=True, text=True, timeout=2, check=False).stdout.split()
            if 'via' in route:
                address = route[route.index('via') + 1]
                if address not in result:
                    result.append(address)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        pass
    return result
