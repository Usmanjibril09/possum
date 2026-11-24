"""POSSUM training. Usage: python src/train.py b6"""
import sys, random, collections, yaml, numpy as np, torch, torch.nn as nn
C = yaml.safe_load(open("configs/config.yaml")); D = C["b6_d3o"]
PH = ["idle", "recon", "access", "lateral", "impact"]
PROB = [{"recon": .75, "access": .60, "lateral": .35, "impact": .15},   # a1 honeypot   (Eq. 19)
        {"recon": .70, "access": .45, "lateral": .25, "impact": .10},   # a2 IP shuffle (Eq. 20)
        {"recon": .80, "access": .50, "lateral": .40, "impact": .15},   # a3 telemetry  (Eq. 21)
        {"recon": .25, "access": .60, "lateral": .85, "impact": .75}]   # a4 isolation  (Eq. 22)
COST, TTL0 = [0.05, 0.03, 0.02, 0.08, 0.001], [25, 18, 22]
ACTIONS = ["B4", "B7", "B3", "B1", "B0"]   # honeypot, MTD, fake telemetry, isolation, no-op -> POSSUM modes

class Env:
    """D3O-IIoT attacker-phase environment adapted to Modbus session features (8-dim state)."""
    def reset(s, rng):
        s.r, s.atk, s.ph, s.ttl, s.iso, s.eng, s.t = rng, rng.random() < 0.5, 0, [0, 0, 0], 0., 0, 0
        s.ph = 1 if s.atk else 0          # attacks start at recon (as in D3O-IIoT)
        return s.obs()
    def obs(s):
        r, a, p = s.r, s.atk, s.ph; n = lambda m, sd: float(np.clip(m + r.normal(0, sd), 0, 1))
        return np.array([n(0.15 + 0.18 * p if a else 0.15, .12), n(0.1 + 0.2 * p if a else 0.1, .1),
                         n(0.2 * p if a else 0.05, .08), n(0.6 if a and p == 1 else 0.3, .1),
                         s.ttl[0] / 25, s.ttl[1] / 18, s.ttl[2] / 22, s.iso], np.float32)
    def step(s, a):
        A = F = 0
        if a < 3: s.ttl[a] = TTL0[a]
        if a == 3: s.iso = 1.
        if s.atk and s.ph > 0 and a < 4 and s.r.random() < PROB[a][PH[s.ph]]: A = 1
        if not s.atk and a != 4: F = 1
        if A and a < 3: s.eng += 1
        w = D["w"]; rew = w[0] * A + w[1] * min(s.eng / 25, 1) - w[2] * F - w[3] * COST[a]
        s.ttl = [max(0, x - 1) for x in s.ttl]; s.t += 1
        done = bool(A) or s.t >= D["steps"]
        if s.atk and not A:
            if s.ph < 4 and s.r.random() < 0.15: s.ph += 1
            elif s.ph == 4 and s.r.random() < 0.05: done = True          # attacker success
        return s.obs(), rew, done, A, F

class Duel(nn.Module):
    """Dueling DQN (Eq. 9-13): shared 128-64, value 32-1, advantage 32-|A|."""
    def __init__(s, n=8, k=5):
        super().__init__()
        s.f = nn.Sequential(nn.Linear(n, 128), nn.ReLU(), nn.Linear(128, 64), nn.ReLU())
        s.v = nn.Sequential(nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 1))
        s.a = nn.Sequential(nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, k))
    def forward(s, x):
        h = s.f(x); a = s.a(h); return s.v(h) + a - a.mean(1, keepdim=True)

def train_b6():
    random.seed(D["seed"]); np.random.seed(D["seed"]); torch.manual_seed(D["seed"])
    rng, env, q, tq = np.random.default_rng(D["seed"]), Env(), Duel(), Duel()
    tq.load_state_dict(q.state_dict()); opt = torch.optim.Adam(q.parameters(), lr=D["lr"])
    buf, (eps, emin, dec) = collections.deque(maxlen=D["buffer"]), D["eps"]
    for ep in range(D["episodes"]):
        s, done, R = env.reset(rng), False, 0.
        while not done:
            a = random.randrange(5) if random.random() < eps else int(q(torch.tensor(s)[None]).argmax())
            s2, r, done, _, _ = env.step(a); buf.append((s, a, r, s2, done)); s, R = s2, R + r
            if len(buf) >= D["batch"]:
                b = random.sample(buf, D["batch"]); S, A_, Rw, S2, Dn = map(np.array, zip(*b))
                S, S2 = torch.tensor(S), torch.tensor(S2)
                with torch.no_grad():
                    y = torch.tensor(Rw, dtype=torch.float32) + D["gamma"] * tq(S2).max(1).values * (1 - torch.tensor(Dn, dtype=torch.float32))
                loss = nn.functional.mse_loss(q(S).gather(1, torch.tensor(A_)[:, None]).squeeze(1), y)
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(q.parameters(), 1.0); opt.step()
                for p, tp in zip(q.parameters(), tq.parameters()): tp.data.mul_(1 - D["tau"]).add_(D["tau"] * p.data)
        eps = max(emin, eps * dec)
        if ep % 25 == 0: print(f"episode {ep:3d} reward {R:6.2f} eps {eps:.3f}", flush=True)
    mit = atk = fp = ben = 0; acts = collections.Counter()
    for _ in range(D["eval_episodes"]):
        s, done = env.reset(rng), False
        while not done:
            a = int(q(torch.tensor(s)[None]).argmax()); acts[ACTIONS[a]] += 1
            s, _, done, A, F = env.step(a)
            if env.atk: atk += 1; mit += A
            else: ben += 1; fp += F
    tot = sum(acts.values())
    print(f"\nEval ({D['eval_episodes']} ep): AMR {100*mit/max(atk,1):.1f}% | FAR {100*fp/max(ben,1):.1f}%")
    print("Action share:", {k: f"{100*v/tot:.1f}%" for k, v in acts.items()})
    torch.save(q.state_dict(), "results/b6_d3o.pt"); print("saved results/b6_d3o.pt")

if __name__ == "__main__":
    {"b6": train_b6}[sys.argv[1]]()
