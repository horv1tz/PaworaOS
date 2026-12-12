"""Capture the initial device inventory for this installer process only."""
import json
import runpy

jobs = runpy.run_path('/usr/lib/calamares/modules/pawora/main.py')
print(json.dumps({disk['path']: jobs['disk_identity'](disk)
                  for disk in jobs['block_devices']() if disk['type'] == 'disk'}))
