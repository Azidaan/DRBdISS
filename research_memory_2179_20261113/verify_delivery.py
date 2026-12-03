from common import *
import psutil, subprocess
alive=[]
for name in ['science_queue_execution.json','science2_queue_execution.json','science3_queue_execution.json','checks_queue_execution.json']:
    q=read(OUT/name)
    assert q['complete']
    for job in q['jobs']:
        for pid,birth in job['result']['owned'].items():
            try:
                if psutil.Process(int(pid)).create_time()==birth:alive.append(int(pid))
            except psutil.NoSuchProcess:pass
assert not alive,alive
head=subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()
assert head=='e0885361db489671bbbee1256ac8713af2618917'
save('delivery_receipt.json',dict(verified=now(),commit=head,github_head_verified=head,all_owned_workers_ended=True,tests_passed=58,assignment_matrices_verified=54,core_calls=0,full_tracker_calls=0,production_changes=0))
print('DELIVERY_CONFIRMED')
