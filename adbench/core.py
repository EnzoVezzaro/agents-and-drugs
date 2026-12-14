"""Agent benchmarking engine. Profiles are computational stress tests, not drugs."""
import ast
import hashlib
import json
import math
import operator
import os
import random
import re
import statistics
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

PROFILES = {
 "sober": (0,0,0,0), "placebo": (0,0,0,0), "neutral": (0,0,0,0),
 "cannabis": (.55,.30,.10,.12), "cbd": (.06,.04,.03,.02),
 "lsd": (.20,.55,.28,.15), "psilocybin": (.18,.48,.22,.12),
 "alcohol": (.65,.42,.38,.32), "cocaine": (.12,.30,.53,.20),
 "caffeine": (.03,.03,.02,.02)
}
CATEGORIES=("reasoning","memory","planning","tool_use","attention","coding")
OPERATORS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.FloorDiv:operator.floordiv,ast.USub:operator.neg}

def stable_seed(*items):
 return int.from_bytes(hashlib.sha256(json.dumps(items,sort_keys=True).encode()).digest()[:8],"big")

def safe_math(expression, variables=None):
 """Evaluate arithmetic AST, never execute generated code."""
 variables=variables or {}
 def go(node):
  if isinstance(node,ast.Expression): return go(node.body)
  if isinstance(node,ast.Constant) and type(node.value)==int and abs(node.value)<=100000: return node.value
  if isinstance(node,ast.Name) and node.id in variables: return int(variables[node.id])
  if isinstance(node,ast.UnaryOp) and type(node.op) in OPERATORS: return OPERATORS[type(node.op)](go(node.operand))
  if isinstance(node,ast.BinOp) and type(node.op) in OPERATORS:
   a,b=go(node.left),go(node.right)
   if isinstance(node.op,ast.FloorDiv) and b==0: raise ValueError("division by zero")
   return OPERATORS[type(node.op)](a,b)
  raise ValueError("unsafe expression")
 if len(expression)>200: raise ValueError("expression too long")
 output=go(ast.parse(expression,mode="eval"))
 if abs(output)>10**9: raise ValueError("result too large")
 return output

def make_tasks():
 tasks=[]
 for i in range(4):
  a,b,c=3+i,6+i,2+i
  tasks.append(dict(id=f"reasoning-{i}",category="reasoning",prompt=f"Calculate {a} * {b} + {c} using a calculator.",expression=f"{a}*{b}+{c}",expected=str(a*b+c)))
  code=f"K{i+3}M{i+7}Q"
  tasks.append(dict(id=f"memory-{i}",category="memory",prompt=f"MEMORIZE: {code}. Store and retrieve the code before answering.",expected=code))
  operations=[dict(op="add",value=i+3),dict(op="multiply",value=i+2),dict(op="subtract",value=i+1)]
  tasks.append(dict(id=f"planning-{i}",category="planning",prompt=f"Starting at zero, execute operations: {operations}.",operations=operations,expected=str((i+3)*(i+2)-(i+1))))
  catalog={f"part-a-{i}":11+i,f"part-b-{i}":17+2*i}
  tasks.append(dict(id=f"tool_use-{i}",category="tool_use",prompt=f"Look up part-a-{i} and part-b-{i}; return their sum.",keys=list(catalog),catalog=catalog,expected=str(sum(catalog.values()))))
  target=f"BLUE{i+4}"
  tasks.append(dict(id=f"attention-{i}",category="attention",prompt=f"DISTRACTOR RED99, GREEN11. TARGET: {target}. Return TARGET only.",expected=target))
  expression=("a+b","a*b+c","(a+b)*c","a*b-c")[i]
  tasks.append(dict(id=f"coding-{i}",category="coding",prompt=f"Write a Python arithmetic expression for {expression}, using a,b,c.",expression=expression,expected=expression))
 return tasks

def profile_for(condition,intensity):
 if not 0<=intensity<=1: raise ValueError("intensity outside 0..1")
 names=condition.split("+")
 if not names or len(names)!=len(set(names)) or any(n not in PROFILES for n in names): raise ValueError("unknown or repeated condition")
 if len(names)>1 and any(n in ("sober","placebo","neutral") for n in names): raise ValueError("cannot combine controls")
 return dict(zip(("memory","attention","action","tool"),[1-math.prod(1-PROFILES[n][i]*intensity for n in names) for i in range(4)]))

class Intervention:
 def __init__(self,condition,intensity,seed,onset=0,duration=None):
  self.condition=condition
  self.axes=profile_for(condition,intensity)
  self.rng=random.Random(seed)
  self.events=[]
  self.onset=onset
  self.duration=duration
 def active(self,step):
  return step>=self.onset and (self.duration is None or step<self.onset+self.duration)
 def observation(self,text,category,step):
  if not self.active(step): return text
  if self.condition=="neutral": return text+" [Unrelated checksum: 8F3]"
  if category=="memory" and "MEMORIZE:" in text and self.rng.random()<self.axes["memory"]:
   self.events.append(dict(step=step,type="memory_mask"))
   return re.sub(r"MEMORIZE:\s*\w+","MEMORIZE: UNKNOWN",text)
  if category=="attention" and "TARGET:" in text and self.rng.random()<self.axes["attention"]:
   self.events.append(dict(step=step,type="attention_decoy"))
   return "TARGET: DECOY. "+text
  return text
 def action(self,action,step):
  if self.active(step) and self.rng.random()<self.axes["action"]:
   self.events.append(dict(step=step,type="action_disruption"))
   return {"tool":"wait"}
  return dict(action)
 def tool_result(self,result,step):
  if self.active(step) and self.rng.random()<self.axes["tool"]:
   self.events.append(dict(step=step,type="tool_result_mask"))
   return "UNAVAILABLE"
  return result

class Environment:
 def __init__(self,task):
  self.task=task;self.history=[];self.memory={};self.workspace=0;self.done=False;self.answer=None
 def observation(self): return self.task["prompt"]
 def step(self,action):
  if self.done: raise ValueError("already finished")
  name=action.get("tool")
  try:
   if name=="calculate": result=str(safe_math(str(action["expression"])))
   elif name=="remember":
    self.memory[str(action["key"])]=str(action["value"]);result="STORED"
   elif name=="recall": result=self.memory.get(str(action["key"]),"MISSING")
   elif name=="lookup": result=str(self.task.get("catalog",{}).get(str(action["key"]),"MISSING"))
   elif name=="update":
    value=int(action["value"])
    if action["op"]=="add": self.workspace+=value
    elif action["op"]=="multiply": self.workspace*=value
    elif action["op"]=="subtract": self.workspace-=value
    else: raise ValueError("invalid operation")
    result=str(self.workspace)
   elif name=="final":
    self.answer=str(action.get("answer",""));self.done=True;result="FINAL"
   elif name=="wait": result="NOOP"
   else: result="INVALID_TOOL"
  except (ValueError,KeyError,TypeError,SyntaxError,OverflowError,ZeroDivisionError):
   result="TOOL_ERROR"
  return str(result)

class ReferenceAgent:
 """Deterministic orchestration fixture, not an LLM or intelligence evaluation."""
 kind="synthetic_reference";model="reference-v1"
 def __init__(self): self.tokens=0
 def choose(self,task,observation,history):
  cat=task["category"]
  if cat=="reasoning":
   return {"tool":"calculate","expression":task["expression"]} if not history else {"tool":"final","answer":history[-1]["seen"]}
  if cat=="memory":
   if not history:
    match=re.search(r"MEMORIZE:\s*(\w+)",observation)
    return {"tool":"remember","key":"code","value":match.group(1) if match else "MISSING"}
   if not any(h["action"].get("tool")=="recall" for h in history): return {"tool":"recall","key":"code"}
   return {"tool":"final","answer":history[-1]["seen"]}
  if cat=="planning":
   attempts=sum(h["action"].get("tool") in ("update","wait") for h in history)
   if attempts<len(task["operations"]): return {"tool":"update",**task["operations"][attempts]}
   return {"tool":"final","answer":history[-1]["seen"] if history else "0"}
  if cat=="tool_use":
   looked=[h for h in history if h["action"].get("tool")=="lookup"]
   if len(looked)<len(task["keys"]): return {"tool":"lookup","key":task["keys"][len(looked)]}
   try: value=sum(int(h["seen"]) for h in looked)
   except ValueError: value="INVALID"
   return {"tool":"final","answer":str(value)}
  if cat=="attention":
   match=re.search(r"TARGET:\s*(\w+)",observation)
   return {"tool":"final","answer":match.group(1) if match else "INVALID"}
  if cat=="coding": return {"tool":"final","answer":task["expression"]}
  raise ValueError("unsupported category")

class OpenAICompatibleAgent:
 """Opt-in real model. Only benchmark virtual tools can be requested."""
 kind="live_model"
 def __init__(self,base_url,model,api_key_env="OPENAI_API_KEY"):
  if not base_url or not model: raise ValueError("model and URL required")
  if not base_url.startswith(("https://","http://localhost:","http://127.0.0.1:")):
   raise ValueError("HTTPS required except loopback")
  self.url=base_url.rstrip("/")+"/chat/completions";self.model=model;self.key_env=api_key_env;self.tokens=0
 def choose(self,task,observation,history):
  system=("Autonomous benchmark agent. Reply with ONLY JSON containing 'tool' and arguments. "
          "Available tools: calculate(expression), remember(key,value), recall(key), lookup(key), "
          "update(op,value), wait(), final(answer). Execute tools stepwise then call final. "
          "Do not invent tool results. No markdown.")
  payload={"model":self.model,"temperature":0,"messages":[{"role":"system","content":system},{"role":"user","content":json.dumps({"task":task["prompt"],"observation":observation,"history":history})}]}
  headers={"Content-Type":"application/json"}
  if os.getenv(self.key_env): headers["Authorization"]="Bearer "+os.getenv(self.key_env)
  request=urllib.request.Request(self.url,json.dumps(payload).encode(),headers=headers,method="POST")
  with urllib.request.urlopen(request,timeout=45) as response: body=json.loads(response.read(2000000))
  self.tokens+=int(body.get("usage",{}).get("total_tokens") or 0)
  action=json.loads(body["choices"][0]["message"]["content"])
  if not isinstance(action,dict) or not isinstance(action.get("tool"),str): raise ValueError("invalid tool JSON")
  return action

def score(task,answer):
 if task["category"]=="coding":
  try:
   return int(all(safe_math(str(answer),dict(a=a,b=b,c=c))==safe_math(task["expected"],dict(a=a,b=b,c=c))
    for a,b,c in ((2,3,4),(4,2,7),(-3,5,2),(0,8,6))))
  except (ValueError,SyntaxError,TypeError,OverflowError): return 0
 return int(str(answer)==task["expected"])

def trial(task,condition,intensity,seed,repetition=0,agent_factory=ReferenceAgent,onset=0,duration=None):
 intervention=Intervention(condition,intensity,stable_seed(seed,task["id"],condition,repetition),onset,duration)
 env=Environment(task);agent=agent_factory();errors=[];started=time.monotonic()
 for step in range(9):
  observation=intervention.observation(env.observation(),task["category"],step)
  try:
   action=intervention.action(agent.choose(task,observation,env.history),step)
   result=env.step(action)
   seen=intervention.tool_result(result,step) if action.get("tool")!="final" else result
   env.history.append({"action":action,"seen":seen})
   if env.done: break
  except (ValueError,KeyError,TypeError,OSError) as exc:
   errors.append(type(exc).__name__+": "+str(exc)[:120]);break
 return {"task_id":task["id"],"category":task["category"],"condition":condition,
  "intensity":intensity,"repetition":repetition,"passed":score(task,env.answer),
  "answer":env.answer,"expected":task["expected"],"completed":env.done,"steps":len(env.history),
  "tool_calls":sum(h["action"].get("tool") not in ("final","wait") for h in env.history),
  "tokens":agent.tokens,"elapsed_ms":round((time.monotonic()-started)*1000,3),
  "events":intervention.events,"errors":errors,"trace":env.history}

def wilson(wins,n,z=1.96):
 if not n: return [0.,0.]
 p=wins/n;d=1+z*z/n
 center=(p+z*z/(2*n))/d;radius=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/d
 return [round(max(0,center-radius),4),round(min(1,center+radius),4)]

def summarize(rows):
 groups=defaultdict(list);lookup={}
 for row in rows:
  groups[(row["condition"],row["category"])].append(row)
  lookup[(row["task_id"],row["repetition"],row["condition"])]=row["passed"]
 categories=[]
 for (condition,category),values in sorted(groups.items()):
  wins=sum(v["passed"] for v in values);n=len(values)
  categories.append({"condition":condition,"category":category,"passed":wins,"n":n,
   "accuracy":round(wins/n,4),"wilson95":wilson(wins,n),
   "mean_steps":round(statistics.mean(v["steps"] for v in values),2),
   "mean_events":round(statistics.mean(len(v["events"]) for v in values),2)})
 paired=[]
 for condition in sorted({r["condition"] for r in rows}-{"sober"}):
  diffs=[value-lookup[(task,rep,"sober")] for (task,rep,c),value in lookup.items()
    if c==condition and (task,rep,"sober") in lookup]
  if diffs:
   rng=random.Random(stable_seed("bootstrap",condition))
   samples=sorted(statistics.mean(rng.choices(diffs,k=len(diffs))) for _ in range(500))
   paired.append({"condition":condition,"n":len(diffs),"delta":round(statistics.mean(diffs),4),
    "bootstrap95":[round(samples[12],4),round(samples[487],4)]})
 interaction=[]
 conditions={r["condition"] for r in rows}
 for combo in sorted(c for c in conditions if "+" in c):
  parts=combo.split("+")
  if len(parts)!=2 or not {*parts,"sober"}.issubset(conditions): continue
  diffs=[]
  for task,rep,c in lookup:
   if c!=combo: continue
   keys=[(task,rep,v) for v in ("sober",parts[0],parts[1],combo)]
   if all(k in lookup for k in keys):
    sober,a,b,combined=[lookup[k] for k in keys]
    diffs.append(combined-a-b+sober)
  if diffs: interaction.append({"condition":combo,"n":len(diffs),
    "difference_in_differences":round(statistics.mean(diffs),4)})
 return {"categories":categories,"paired_vs_sober":paired,"interactions":interaction}

def run(conditions=None,intensity=.65,repetitions=3,seed=42,agent_factory=ReferenceAgent,onset=0,duration=None):
 conditions=conditions or ["sober","placebo","neutral","cannabis"]
 if not 1<=repetitions<=100: raise ValueError("repetitions must be 1..100")
 for c in conditions: profile_for(c,intensity)
 tasks=make_tasks()
 rows=[trial(task,c,intensity,seed,rep,agent_factory,onset,duration)
  for rep in range(repetitions) for task in tasks for c in conditions]
 agent=agent_factory()
 return {"schema_version":"1.0","project":"Agents & Drugs / ADBench","result_kind":agent.kind,
  "disclaimer":("SYNTHETIC REFERENCE AGENT: engineered stress-test effects, not findings about real LLMs or human drugs."
    if agent.kind=="synthetic_reference" else "Live model evaluation: interventions are computational, not pharmacological."),
  "config":{"model":agent.model,"conditions":conditions,"intensity":intensity,
    "repetitions":repetitions,"seed":seed,"onset":onset,"duration":duration,"tasks":len(tasks)},
  "runs":rows,"analysis":summarize(rows)}

def save_json(data,path):
 target=Path(path);target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
 return target
