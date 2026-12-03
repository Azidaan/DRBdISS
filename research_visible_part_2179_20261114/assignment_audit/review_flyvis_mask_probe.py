"""Read-only numerical review of saved CPU probe; no Torch/model execution."""
import os
os.environ['OMP_NUM_THREADS']=os.environ['OPENBLAS_NUM_THREADS']='2'
import ast,datetime,hashlib,json
from pathlib import Path
import cv2,numpy as np
from scipy.spatial import ConvexHull,cKDTree
ROOT=Path(r'E:\Dissertation');OUT=ROOT/'research_yolo26seg_20261114/flyvis_probe'
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=read(OUT/'protocol.json');result=read(OUT/'result.json');receipt=read(OUT/'prediction_receipt.json')
align=read(OUT/'alignment_audit.json');alignp=read(OUT/'alignment_protocol.json')
models=np.load(OUT/'models.npz',allow_pickle=False);pred=np.load(OUT/'predictions.npz',allow_pickle=False)
inputs_before={str(q.relative_to(ROOT)).replace('\\','/'):sha(q) for q in [OUT/'protocol.json',OUT/'result.json',OUT/'models.npz',OUT/'predictions.npz',OUT/'prediction_receipt.json',OUT/'alignment_audit.json',OUT/'probe.py']}
input_checks={n:sha(ROOT/n)==h for n,h in p['inputs'].items()};assert all(input_checks.values())
assert sha(OUT/'protocol.json')==receipt['inputs_sha256']==result['protocol_sha256']
assert sha(OUT/'probe.py')==receipt['source_sha256']==result['source_sha256']
assert sha(OUT/'models.npz')==receipt['models_sha256']
assert sha(OUT/'predictions.npz')==receipt['predictions_sha256']
assert sha(OUT/'prediction_receipt.json')==result['prediction_receipt_sha256']
align_checks={n:sha(ROOT/n)==h for n,h in alignp['inputs'].items()};assert all(align_checks.values())
assert align['passed'] and all(x['exact'] for x in align['retinal_inputs']+align['png_sources'])
assert align['maximum_retinal_error']==0 and not align['cuda_initialized']
for x in align['png_sources']:
 img=cv2.imread(str(ROOT/f'research_visible_part_2179_20261114/frames/{x["frame"]}.png'))
 assert hashlib.sha256(img.tobytes()).hexdigest()==x['png_pixel_sha256']==x['sequential_pixel_sha256']

g=read(ROOT/'runs/z13_local_peak_20261021/geometry.json');points=np.asarray(g['points'],int);px,py=points.T
hull=ConvexHull(points);tree=cKDTree(points)
masks=np.load(ROOT/'research_visible_part_2179_20261114/mask_review/masks_reviewed.npz',allow_pickle=False)
def masks_for(frame):
 return [masks[f'{frame}_background']|masks[f'{frame}_occluder'],masks[f'{frame}_target'],masks[f'{frame}_neighbor']]
def sample_eye(array):
 im=cv2.resize(array.astype(np.float32),(391,391),interpolation=cv2.INTER_AREA)
 blur=cv2.boxFilter(im,-1,(13,13),normalize=True,borderType=cv2.BORDER_CONSTANT)
 value=blur[py,px]
 return value[:,None] if value.ndim==1 else value
def features(rec):
 image=cv2.imread(str(ROOT/f'research_visible_part_2179_20261114/frames/{rec["frame"]}.png'));x1,y1,x2,y2=rec['crop'];crop=image[y1:y2,x1:x2]
 retinal=np.array([np.load(ROOT/r['path'],allow_pickle=False) for r in rec['retinal']],dtype=np.float32)
 tau=np.geomspace(1.5,32.,17);smooth=np.repeat(retinal[:1],17,axis=0).astype(np.float64)
 for vector in retinal:smooth+=(vector-smooth)/tau[:,None]
 return {'FlyVis34':np.load(ROOT/rec['map'],allow_pickle=False).astype(float),
         'Retina_history34':np.concatenate([smooth,retinal[-1][None,:]-smooth],axis=0).T,
         'Retina_current1':retinal[-1,:,None].astype(float),
         'Raw_gray1':sample_eye(cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)/255.).astype(float),
         'Raw_RGB3':sample_eye(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB)/255.).astype(float)}
feature={r['frame']:features(r) for r in p['records']}
train=next(r for r in p['records'] if r['frame']==1159);x1,y1,x2,y2=train['crop']
coverage=np.stack([sample_eye(m[y1:y2,x1:x2].astype(np.float32))[:,0] for m in masks_for(1159)],axis=1)
keep=coverage.max(1)>=.9;y=coverage.argmax(1)[keep];counts=np.bincount(y,minlength=3)
fit_checks=[]
for arm in p['arms']:
 x=feature[1159][arm][keep];mu=x.mean(0);sd=x.std(0);sd[sd<1e-12]=1;z=(x-mu)/sd
 weight=1/(3*counts[y]);weight/=weight.sum();design=np.column_stack([z,np.ones(len(z))])
 reg=np.zeros((z.shape[1],z.shape[1]+1));reg[:,:-1]=np.eye(z.shape[1])
 a=np.concatenate([design*np.sqrt(weight[:,None]),reg]);b=np.concatenate([np.eye(3)[y]*np.sqrt(weight[:,None]),np.zeros((z.shape[1],3))])
 coef=np.linalg.lstsq(a,b,rcond=None)[0]
 err=max(float(np.max(abs(mu-models[arm+'_mu']))),float(np.max(abs(sd-models[arm+'_sd']))),float(np.max(abs(coef[:-1]-models[arm+'_coef']))),float(np.max(abs(coef[-1]-models[arm+'_intercept']))))
 assert err<1e-10,(arm,err)
 fit_checks.append(dict(arm=arm,method='Independent weighted augmented least-squares with ridge rows and unpenalized intercept; only1159 labels.',maximum_parameter_error=err))

score_checks=[];metrics=[];published={(r['arm'],r['frame']):r for r in result['scores']}
for rec in p['records']:
 frame=rec['frame'];x1,y1,x2,y2=rec['crop'];w=x2-x1;h=y2-y1
 # Exact registered source-pixel centre inverse, not resizing a categorical PNG.
 xs=(np.arange(w)+.5)*391/w-.5;ys=(np.arange(h)+.5)*391/h-.5;coords=np.stack(np.meshgrid(xs,ys),axis=-1).reshape(-1,2)
 inside=(coords@hull.equations[:,:2].T+hull.equations[:,2]<=1e-9).all(1).reshape(h,w)
 idx=tree.query(coords,k=1)[1].reshape(h,w)
 truth=np.full((h,w),-1,int)
 for cls,m in enumerate(masks_for(frame)):truth[m[y1:y2,x1:x2]&inside]=cls
 valid=truth>=0
 eye_coords=np.stack(np.meshgrid(np.arange(391),np.arange(391)),axis=-1).reshape(-1,2)
 eye_idx=tree.query(eye_coords,k=1)[1].reshape(391,391)
 for arm in p['arms']:
  scores=((feature[frame][arm]-models[arm+'_mu'])/models[arm+'_sd'])@models[arm+'_coef']+models[arm+'_intercept']
  score_error=float(np.max(abs(scores-pred[f'{arm}_{frame}_score'])));assert score_error<1e-10
  cells=scores.argmax(1);assert np.array_equal(cells,pred[f'{arm}_{frame}_cells'])
  raster=pred[f'{arm}_{frame}_raster'];assert np.array_equal(raster[py,px],cells)
  rv=raster>=0;assert np.array_equal(raster[rv],cells[eye_idx][rv])
  # Metric is rebuilt from the saved raster values at all receptor locations.
  est=raster[py,px][idx]
  cm=np.zeros((3,3),int)
  for cls in range(3):
   for guess in range(3):cm[cls,guess]=np.count_nonzero(valid&(truth==cls)&(est==guess))
  clsrows=[]
  for cls in range(3):
   actual=(truth==cls)&valid;guess=(est==cls)&valid;intersection=int(np.count_nonzero(actual&guess));union=int(np.count_nonzero(actual|guess))
   clsrows.append(dict(class_index=cls,tp=intersection,fn=int(actual.sum())-intersection,fp=int(guess.sum())-intersection,iou=intersection/union if union else None))
  mean=float(np.mean([clsrows[1]['iou'],clsrows[2]['iou']]))
  original=published[arm,frame];assert cm.tolist()==original['confusion'];assert mean==original['car_mean_iou'];assert int(valid.sum())==original['valid_pixels']
  for row,orig in zip(clsrows,original['classes']):assert all(row[k]==orig[k] for k in row)
  metrics.append(dict(arm=arm,frame=frame,role=rec['role'],car_mean_iou=mean,classes=clsrows,confusion=cm.tolist(),valid_pixels=int(valid.sum())))
  score_checks.append(dict(arm=arm,frame=frame,maximum_score_error=score_error,raster_consistent_with_scores=True))

assert p['fit_frames']==[1159] and p['evaluation_frames']==[1164,1165]
assert [x['frame'] for x in receipt['label_reads_before_predictions']]==[1159]
assert receipt['eval_labels_read'] is False
saved=datetime.datetime.fromisoformat(receipt['created'])
assert all(datetime.datetime.fromisoformat(x['time'])>saved for x in result['label_access_log'] if x['frame'] in p['evaluation_frames'])
source=(OUT/'probe.py').read_text(encoding='utf8');tree_ast=ast.parse(source)
calls=[dict(line=n.lineno,argument=ast.unparse(n.args[0])) for n in ast.walk(tree_ast) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='known_labels']
assert sorted(x['argument'] for x in calls)==['1159','frame']
for n,h in inputs_before.items():assert sha(ROOT/n)==h
review=dict(passed=True,created=datetime.datetime.now().astimezone().isoformat(),reviewer='assignment_audit',
 independent_method='Numpy-only reconstruction from stored391raster receptor labels, manual known pixels and exact eye support; boolean intersections/unions and full confusion checked. Models reproduced by augmented least squares using1159labels only. No producer probe import/execution, noTorch/GPU/core/tracker.',
 input_sha256=inputs_before,all37_protocol_hashes_match=all(input_checks.values()),alignment_protocol_hashes_match=all(align_checks.values()),alignment_receipt_passed=True,alignment_scope='Read-only audit of source-bound alignment receipt and current decoded PNG pixel hashes; retinal alignment Torch reconstruction was not rerun by this reviewer.',
 no_evaluation_fit_labels=dict(training_frames=[1159],evaluation_frames=[1164,1165],stored_models_reproduced_from_training_only=True,prediction_receipt_precedes_evaluation_label_access=True,source_calls=calls,conclusion='Saved code, coefficient reconstruction and receipt agree: evaluation members were used only for scoring after models and all predictions were saved.'),
 training_accepted_cells_by_class=counts.tolist(),fit_parameter_checks=fit_checks,score_and_raster_checks=score_checks,metrics=metrics,
 scientific_gate=dict(local_feasibility_met=all(z['classes'][k]['iou']>=.5 for z in metrics if z['arm']=='FlyVis34' and z['role']=='evaluation' for k in [1,2]),additional_flyvis_benefit_met=all(published['FlyVis34',f]['car_mean_iou']>published['Retina_history34',f]['car_mean_iou'] for f in [1164,1165])),
 interpretation_ru='Числа воспроизведены без расхождений: средний IoU двух уверенных частей FlyVis на1164равен0,09466705263380629, на1165—0,08815582305835312. Оба зарегистрированных научных допуска не пройдены. Это отрицательный результат данного линейного считывания сохранённых карт; он не доказывает невозможность иной сегментации или пользу полного трекера.',
 holdout_manual_masks_stay_frozen=True,holdout_scope='This review reads another experiment after holdout masks were frozen; no heldout mask, case, ROI or criterion is changed in response.',new_core_calls=0,gpu_calls=0,torch_imported=False,full_tracker_calls=0)
with (OUT/'independent_assignment_review.json').open('x',encoding='utf8') as f:json.dump(review,f,ensure_ascii=False,indent=2);f.write('\n')
print(json.dumps({'passed':True,'fit_max_error':max(x['maximum_parameter_error'] for x in fit_checks),'metrics_exact':len(metrics),'science':review['scientific_gate']},ensure_ascii=False))
