import numpy as np
from scipy.optimize import linear_sum_assignment
import physics as p

SCENES = {
    "depth_pair": [[0,0,-8,1900],[0,0,0,1400]],
    "lateral_pair": [[1,-1,8,1800],[3,-1,8,1550]],
    "edge_depth_pair": [[4,2,-8,1900],[4,2,0,1600]],
    "edge_asymmetric": [[-4,-3,16,1750],[3,4,-8,1300]],
    "sparse_4": [[-3,1,-24,1700],[3,-4,0,1250],[0,-2,16,940],[4,4,24,2000]],
}

def metrics(prediction, emitters, truth, data):
    truth = np.asarray(truth)
    coords = np.asarray(emitters)
    if not len(coords):
        return {"omissions":len(truth),"false_positives":0,"matched":[],"deviance_per_pixel":p.deviance(data,prediction)/data.size}
    delta = coords[:,None,:3]-truth[None,:,:3]
    length = np.linalg.norm(delta/np.array([1,1,5]),axis=2)
    rows, cols = linear_sum_assignment(length)
    matches = [{"lateral_um":float(np.linalg.norm(delta[i,j,:2])), "axial_um":float(abs(delta[i,j,2])),
                "photon_relative_error":float(abs(coords[i,3]-truth[j,3])/truth[j,3])}
               for i,j in zip(rows,cols,strict=True)]
    return {"omissions":int(len(truth)-len(matches)),"false_positives":int(len(coords)-len(matches)),
            "matched":matches,"deviance_per_pixel":p.deviance(data,prediction)/data.size}

def pass_scene(result):
    return (result["omissions"]==result["false_positives"]==0 and .60<=result["deviance_per_pixel"]<=1.42
            and all(q["lateral_um"] <= 1.01 and q["axial_um"] <= 2.1 and q["photon_relative_error"] <= .32
                    for q in result["matched"]))
