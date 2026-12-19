# Mathematical specification

## 1. State, action, and observable event

Use integer currency ticks and one-lot agent orders. At round t, the state is
(q,z,h): inventory q in {-4,...,4}, previous observed aggressor direction z in
{-1,0,+1}, and h rounds remaining. A quote action a=(b,d) takes bid and ask
distances in {0,1,2,3}; 0 suppresses that side. Reject actions that could violate
inventory bounds. Inventory and lagged direction are known before an action.

Let outcome o=(s,k,m) be aggressive order direction s, penetration level k,
and the next exogenous one-tick midpoint movement m. A zero-flow event has
k=0; nonzero flow has k in {1,2,3}. Estimate the conditional event distribution
P(o|z) with multinomial pseudo-counts 0.05. The pooled comparator shares the
same distribution across all lagged-direction rows.

The exact one-lot fill variable is:

    f(q,a,o) = 1{ s=-1, b>0, k>=b } - 1{ s=+1, d>0, k>=d }

q' = q + f and z' = s. The execution rule arises from two background lots
at each tick, price-time priority, and the aggressor sweeping 2k+1 lots
with a marketable limit at depth k. FIFO and independent ledger tests verify
this equation; it is not asserted to model the true probability of queue fills.

## 2. Ledger, mark-to-market, and net rewards

Let M_t denote the reference midpoint, X_t cash, q inventory, d_f the quoted
distance for the filled side (zero if no fill), c per-lot exchange fee.
A filled order trades at M_t - sign(f)d_f. Cash changes by
-f(M_t - sign(f)d_f) - c|f|. The next midpoint is M_t+m.

The one-round marked P&L is exactly

    g(q,a,o) = |f|(d_f-c) + q' m.

The utility criterion subtracts a running quadratic inventory penalty:

    u(q,a,o) = g(q,a,o) - eta (q')^2.

The terminal marked portfolio is reduced by L|q_T| for liquidation, modeled
as a fixed conservative cost per remaining lot. Parameters in the protocol:
c=0.12, eta=0.035, L=1.1. Units are tick-lots, not dollars. This specific choice
of risk criterion is tractable and transparent; it is not a claim that an
actual trader maximizes this utility.

## 3. Finite-horizon exact control

For h=0 set V_0(q,z)=-L|q|. For h>=1,

    V_h(q,z) =
      max_{a feasible(q)} sum_o P(o|z)
      [ u(q,a,o) + V_{h-1}(q+f(q,a,o), s(o)) ].

There are 9 inventories, 3 lagged signals, at most 16 feasible actions,
21 event atoms, and 80 time steps. Backward induction is exact for this
finite model. By induction on h, conditioned on the current state, the
maximizer achieves optimal expected remaining utility for the supplied
probability kernel. No optimization is performed on future realized tapes.

For a fixed policy replace max with its chosen action: this computes exact
expected utility under a known synthetic kernel. Comparing an estimated policy
with a policy receiving generator probabilities gives an oracle upper bound.
A forecast can reduce squared prediction error yet not improve decisions if
the baseline actions are already near optimal or if estimating a richer kernel
creates noise. The post-run diagnostic in this project exposes this distinction.

## 4. Exploratory distributionally robust MDP

An additional research extension addresses model uncertainty. Define total
variation as TV(p,q) = 0.5 ||p-q||_1. For a nominal probability row p_z,
allow nature to choose any r in the simplex satisfying TV(r,p_z)<=epsilon.

    W_0(q,z) = -L|q|
    W_h(q,z) = max_a min_{r in B_TV(p_z,epsilon)}
       sum_o r_o [u(q,a,o) + W_{h-1}(q+f,s)].

This is a rectangular, state-action-wise ambiguity model, not uncertainty
in a single fixed global distribution. The pessimistic Bellman recursion
is the correct dynamic game for that assumption. It may be too conservative.

The inner problem is a finite linear program. Let the vector of continuation
scores be v. Any admissible redistribution moves at most epsilon total
probability mass from source atoms to destination atoms. Moving mass from
a larger v to a smaller v decreases objective by mass times their score
difference. Sort scores ascending; fill the lowest-score atoms using mass
from the highest-score atoms until the budget, donor mass, receiver capacity,
or positive score difference is exhausted. An exchange argument proves
optimality: any allocation moving mass between a less profitable donor/receiver
pair can be swapped to an extreme pair without increasing the objective.
An independent LP with auxiliary absolute-deviation variables validates the
algorithm against 20 random instances.

Radius 0 exactly recovers nominal dynamic programming. The minimax value is
nonincreasing in radius. Radii 0.02, 0.05 and 0.10 are illustrative sensitivity
parameters, not calibrated confidence sets. They are evaluated against
synthetic kernels without selecting a "best" radius on the test set.

## 5. Experimental design and uncertainty

Train and test tapes are separated by seed. Shared event tapes make policy
contrasts paired. Each batch contains fixed-length independent paths, so
resampling paths preserves within-path dependence. The primary result uses
2,000 paired path bootstrap resamples to estimate a 95% percentile interval.
This is Monte Carlo uncertainty conditional on the chosen generator; neither
model risk nor external validity is captured by that interval.

The model has a known event law, making exact expected-value diagnosis
possible. The primary question is not whether the policy can earn a positive
number in an artificial simulator, but whether a useful predictive signal
improves decisions over an otherwise matched simpler policy.

## 6. Important distinctions from real quantitative market making

The Avellaneda–Stoikov paper motivates inventory-aware quoting, but this
specific finite-state model is not a direct numerical solution of that paper's
continuous-time HJB. There is no Brownian-motion fit, Hawkes fit, or hidden
state filter in version 0.1. The simulator assumes exogenous changes, synchronous
execution, deterministic background depths and replenishment. In actual data,
queue position, latency, hidden orders, cancellations and interaction between
our orders and other participants alter fills. Historical replay by itself
cannot supply reliable counterfactual fills. The next release must address
empirical and execution-model validation before claiming practical relevance.
