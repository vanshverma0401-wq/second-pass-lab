"""Timetable optimization. Only the listed public fields enter prompts."""
from itertools import combinations

TITLE = "Timed transfers with fare passes"
BRIEF = """Repair a three-file journey planner (core.py, rules.py, solution.py) with
entry point solution.solve(case). All input keys and output keys are exact.
Input has keys start, end, ready, limit, change, legs. Stops start and end
are distinct integers 0..4. ready is an integer 0..9. limit is an integer
ready..20. change is a list of five integers 0..3 (minimum minutes to switch
a line at each stop). legs is an unordered list of 0..10 scheduled rides.
The zero-based position is a ride's ID. Equal rows still have distinct IDs.
Each row is [origin,destination,departure,arrival,line,fare]. Stops are
different and in 0..4, times in 0..20 with departure < arrival, line in
0..3, fare in 0..12. Bounds inclusive, numbers are integers, excluding bool.

A journey starts at start, departs at or after ready, and stops immediately
on reaching end no later than limit. There is no boarding delay initially.
After a ride, either board at its destination on the same line at or after
arrival, or on another line at or after arrival + change[destination].
Revisits are allowed. Choose any subset of scheduled rides in feasible order.

Pay the full fare on boarding unless a timed pass covers that boarding.
Each full payment, including a zero fare, creates a new pass for ONLY that
line, covering boardings whose departure is strictly less than the paying
departure plus 6. Each line keeps its own pass. Covered rides are free and
never renew the pass. The first time the cumulative fare for the journey
would exceed 10, cap that total at 10 for the rest of this journey.

Rank journeys first by minimum total paid, then earliest final arrival,
then fewest changes of line between consecutive rides. Do not rank by
number of rides. Return exactly {"rank":[total,arrival,changes],"ways":N,
"path":[ride IDs],"mandatory":[ride IDs]}. N counts distinct ID sequences
tied through all three criteria. path is the lexicographically smallest
tied sequence. mandatory lists the IDs common to every tied sequence,
sorted numerically. If unreachable return {"rank":[],"ways":0,"path":[],
"mandatory":[]}."""

BASE = {
"core.py": '''def options(c, node, time, prev):
    for i, (u, v, dep, arr, line, price) in enumerate(c['legs']):
        wait = c['change'][node] if prev is not None else 0
        if u == node and dep >= time + wait and arr <= c['limit']:
            yield i, v, dep, arr, line, price
''',
"rules.py": '''def pay(passes, line, dep, price):
    free = dep <= passes.get(line, -1)
    return (0 if free else price), {line: dep + 6}

def result(found):
    if not found:
        return {'rank': [], 'path': [], 'mandatory': [], 'ways': 0}
    rank, path = min(found)
    return {'rank': list(rank), 'path': path, 'ways': 1, 'mandatory': path}
''',
"solution.py": '''from core import options
from rules import pay, result

def solve(case):
    best = {}
    answers = []
    def walk(node, time, prev, passes, price, count, path):
        if price >= best.get((node, time), 1000):
            return
        best[node, time] = price
        if node == case['end']:
            answers.append(((price, time, count), path))
            return
        for i,v,d,a,line,cost in options(case, node, time, prev):
            fee, new = pay(passes, line, d, cost)
            walk(v,a,line,new,price+fee,count+int(prev is not None),path+[i])
    walk(case['start'],case['ready'],None,{},0,0,[])
    return result(answers)
'''}

REFERENCE = {
"core.py": BASE["core.py"].replace('prev is not None','prev is not None and prev != line'),
"rules.py": '''def pay(passes, line, dep, price):
    if dep < passes.get(line, -1):
        return 0, passes
    return price, {**passes, line: dep + 6}

def result(found):
    if not found:
        return {'rank': [], 'path': [], 'mandatory': [], 'ways': 0}
    rank = min(r for r, path in found)
    paths = [path for r, path in found if r == rank]
    common = set.intersection(*(set(path) for path in paths))
    return {'rank': list(rank), 'path': min(paths), 'ways': len(paths), 'mandatory': sorted(common)}
''',
"solution.py": '''from core import options
from rules import pay, result

def solve(case):
    answers = []
    def walk(node, time, prev, passes, price, count, path):
        if node == case['end']:
            answers.append(((price, time, count), path))
            return
        for i,v,d,a,line,cost in options(case, node, time, prev):
            fee, new = pay(passes, line, d, cost)
            walk(v,a,line,new,min(10, price+fee),count+int(prev is not None and prev != line),path+[i])
    walk(case['start'],case['ready'],None,{},0,0,[])
    return result(answers)
'''}


def mutate(name, old, new):
    assert REFERENCE[name].count(old)==1
    return {**REFERENCE, name: REFERENCE[name].replace(old, new)}


MUTANTS = {
    "inclusive":mutate("rules.py", "dep < passes", "dep <= passes"),
    "renew":mutate("rules.py","return 0, passes","return 0, {**passes, line: dep+6}"),
    "last_line":mutate("rules.py","{**passes, line:", "{line:"),
    "ties":mutate("rules.py","len(paths)", "1"),
    "no_cap":mutate("solution.py","min(10, price+fee)", "price+fee"),
    "wait":mutate("core.py"," and prev != line",""),
}


def validate(c):
    def valid(test):
        if not test:
            raise ValueError("invalid timetable")
    def bound(v, lo, hi):
        valid(type(v) is int and lo <= v <= hi)
    valid(type(c) is dict and set(c)=={'start','end','ready','limit','change','legs'})
    bound(c['start'],0,4)
    bound(c['end'],0,4)
    valid(c['end']!=c['start'])
    bound(c['ready'],0,9)
    bound(c['limit'],c['ready'],20)
    valid(type(c['change']) is list and len(c['change'])==5)
    for wait in c['change']:
        bound(wait,0,3)
    valid(type(c['legs']) is list and len(c['legs'])<=10)
    for leg in c['legs']:
        valid(type(leg) is list and len(leg)==6)
        u,v,d,a,line,fee=leg
        bound(u,0,4)
        bound(v,0,4)
        valid(u!=v)
        bound(d,0,19)
        bound(a,d+1,20)
        bound(line,0,3)
        bound(fee,0,12)


def oracle(c):
    validate(c)
    # Every feasible path is a subsequence of the scheduled departure order.
    legs=c['legs']
    order=sorted(range(len(legs)),key=lambda i:legs[i][2])
    possible={}
    for n in range(1,len(order)+1):
        for route in combinations(order,n):
            if legs[route[0]][0]!=c['start'] or legs[route[-1]][1]!=c['end']:
                continue
            t, at, changes, total=c['ready'],c['start'],0,0
            last=None
            paid=[-100]*4
            for i in route:
                u,v,d,a,line,fee=legs[i]
                if u!=at or at==c['end'] or a>c['limit']:
                    break
                if last is not None and last!=line:
                    t+=c['change'][at]
                    changes+=1
                if d<t:
                    break
                if d-paid[line]>=6:
                    total+=fee
                    paid[line]=d
                last,t,at=line,a,v
            else:
                possible[route]=[min(total,10),t,changes]
    if not possible:
        return dict(rank=[],ways=0,path=[],mandatory=[])
    rank=min(possible.values())
    winners=[path for path in possible if possible[path]==rank]
    return dict(rank=rank,ways=len(winners),path=list(min(winners)),
                mandatory=[i for i in range(len(legs)) if all(i in path for path in winners)])


def example(legs, rank, path, must, ways=1, wait=0):
    return (dict(start=0,end=3,ready=0,limit=20,change=[wait]*5,legs=legs),
            dict(rank=rank,ways=ways,path=path,mandatory=must))


VISIBLE=[
    example([],[],[],[],0),
    example([[0,3,2,7,1,3]],[3,7,0],[0],[0]),
    example([[0,1,1,3,0,2],[1,3,4,6,1,4]],[6,6,1],[0,1],[0,1]),
]
REGRESSION=[
    example([[0,1,0,1,0,2],[1,3,6,7,0,5]],[7,7,0],[0,1],[0,1]),
    example([[0,1,0,1,2,0],[1,2,3,4,2,9],[2,3,7,8,2,3]],[3,8,0],[0,1,2],[0,1,2]),
    example([[0,1,0,1,1,2],[1,2,1,2,0,3],[2,3,2,3,1,9]],[5,3,2],[0,1,2],[0,1,2]),
    example([[1,3,2,3,2,6],[0,1,0,1,2,4],[0,1,0,1,2,4]],[4,3,0],[1,0],[0],2),
    example([[0,3,0,5,0,10],[0,3,0,4,1,12]],[10,4,0],[1],[1]),
    example([[1,3,3,4,2,1],[0,1,0,3,2,2]],[2,4,0],[1,0],[0,1],wait=3),
    example([[0,1,0,1,0,3],[1,3,1,2,1,3]],[],[],[],0,wait=1),
    example([[0,3,2,5,1,4],[0,1,0,1,0,4],[1,3,2,5,0,7]],[4,5,0],[0],[],2),
]


def draw(rng):
    n=rng.randint(2,5)
    stops=[0]+[rng.choice([1,2,4]) for _ in range(n-1)]+[3]
    ready=rng.randint(0,3)
    tick=ready
    legs=[]
    for u,v in zip(stops,stops[1:]):
        if u==v:
            continue
        end=min(20,tick+rng.randint(1,2))
        legs.append([u,v,tick,end,rng.randrange(3),rng.randrange(13)])
        tick=end+rng.randint(0,2)
    for _ in range(rng.randint(1,10-len(legs))):
        if rng.random()<0.18:
            legs.append(list(rng.choice(legs)))
        else:
            u,v=rng.sample(range(5),2)
            d=rng.randint(0,17)
            legs.append([u,v,d,d+rng.randint(1,3),rng.randrange(4),rng.randrange(13)])
    rng.shuffle(legs)
    return dict(start=0,end=3,ready=ready,limit=rng.randint(ready,20) if rng.random()<.2 else 20,
                change=[rng.choice([0,0,1,2]) for _ in range(5)],legs=legs)
