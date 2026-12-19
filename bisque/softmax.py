"""Regularized multinomial logistic regression with analytic gradient."""
from dataclasses import dataclass
import numpy as np

def probabilities(scores):
    z=scores-scores.max(axis=1,keepdims=True)
    exp=np.exp(z)
    return exp/exp.sum(axis=1,keepdims=True)

def loss_gradient(flat,x,y,penalty):
    w=flat.reshape(x.shape[1],3)
    p=probabilities(x@w)
    n=len(y)
    loss=float(-np.log(np.maximum(p[np.arange(n),y],1e-300)).mean()+penalty/2*np.sum(w[1:]**2))
    d=p.copy();d[np.arange(n),y]-=1
    g=x.T@d/n;g[1:]+=penalty*w[1:]
    return loss,g.ravel()

@dataclass
class Model:
    mean: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    penalty: float
    def predict(self,x):
        x=(np.asarray(x)-self.mean)/self.scale
        return probabilities(np.column_stack((np.ones(len(x)),x))@self.weights)

def fit(x,y,penalty):
    from scipy.optimize import minimize
    x=np.asarray(x,float); y=np.asarray(y,int)
    if penalty<=0 or not np.isfinite(x).all() or not len(y) or not np.isin(y,[0,1,2]).all():raise ValueError("invalid fit")
    if len(np.unique(y))<3:raise ValueError("training target lacks a down, flat or up class; choose a valid horizon/data sample")
    mean=x.mean(axis=0);scale=x.std(axis=0);scale=np.where(scale<1e-12,1.,scale)
    x=np.column_stack((np.ones(len(x)),(x-mean)/scale))
    res=minimize(loss_gradient,np.zeros(x.shape[1]*3),args=(x,y,penalty),method="L-BFGS-B",jac=True,options={"maxiter":500,"ftol":1e-11,"gtol":1e-7})
    if not res.success:raise RuntimeError(f"logistic regression failed: {res.message}")
    return Model(mean,scale,res.x.reshape(x.shape[1],3),penalty)

def losses(p,y):
    return -np.log(np.maximum(p[np.arange(len(y)),y],1e-300))

def metrics(p,y):
    one=np.eye(3)[y]
    return {"log_loss":float(losses(p,y).mean()),
            "brier":float(np.mean(np.sum((p-one)**2,axis=1))),
            "accuracy":float(np.mean(p.argmax(axis=1)==y)),
            "ordinal_mse":float(np.mean((p@np.arange(3)-y)**2))}

def choose(train,val,cols):
    candidates=[]
    for lam in (.001,.01,.1,1.):
        model=fit(train.x[:,cols],train.y,lam)
        score=metrics(model.predict(val.x[:,cols]),val.y)["log_loss"]
        candidates.append((score,lam))
    chosen=min(candidates)[1]
    return fit(np.concatenate((train.x,val.x))[:,cols],np.concatenate((train.y,val.y)),chosen),candidates
