#!/usr/bin/env python
"""Structure-aware antibody diversity selection + substitution visualisation.

Decides the role of every substituted position FROM THE STRUCTURE - no hardcoded
Vernier / DE-loop / VH-VL-interface position list, no rSASA, no antigen paratope.
For each substituted position the side-chain HEAVY atoms (structures may carry
hydrogens - they are ignored) are measured against the partner chain and the CDR
loops, on BOTH the reference WT side chain and the candidate mutant side chain
(whichever contacts closer, cutoff CUT):

  d_partner <= CUT (partner chain)  -> 'interface'  VH-VL packing  -> STABILITY risk
  else d_cdr <= CUT (CDR loops)     -> 'cdr'        Vernier support -> BINDING risk
  else                              -> 'none'       contacts neither = low risk
       (a residue buried in its OWN domain core is 'none' - low VH-VL risk by design)

A substitution is 'risky-critical' iff it is a risky chemistry change (charge flip /
hydrophobic<->hydrophilic / extreme small<->large size) AT an interface or cdr
position. That count (interface weighted x3, cdr x2) is the primary key for picking
the structurally-best representative of each VH+VL-Hamming similarity cluster.

Reads config.py. Writes: validation_report_structural.txt, selected_structural.csv,
roles.json, selection_structural.json, and case_substitutions.pml (PyMOL).

config.py keys:
  CSV          results CSV (columns name, VH, VL, source, CNN_H/L/P, ABB_confidence,
               mutations_from_original, ...)
  REF_NAME     reference row name (the sequence everything is compared to)
  STRUCT_DIR   dir with one IMGT-numbered PDB per candidate named "<name>.pdb"
               (chains H and L). Candidates without a structure -> role 'none' (logged).
  PARENTAL_PDB reference IMGT-numbered PDB (chains H/L)
  N_SELECT     how many to select (single-pool mode)
  SPLIT        optional {"close_kw","diverse_kw","n_close","n_diverse"} for a split
  GATE         "soft" (keep all) | "hard" (drop candidates with >=1 interface risky-crit)
  CUT          side-chain heavy-atom contact cutoff in A (default 4.5)
  PYMOL_BASE   path string written into the .pml's BASE line (where the user loads
               structures locally, e.g. a Windows path). Default: STRUCT_DIR.
  TITLE        report title
"""
import csv, json, itertools, os, glob, sys
import numpy as np
from anarci import anarci
from Bio.PDB import PDBParser
from scipy.cluster.hierarchy import linkage, fcluster, cut_tree
from scipy.spatial.distance import squareform
sys.path.insert(0, os.getcwd())   # config.py lives in the run dir, not the skill dir
import config as C

CUT       = getattr(C, "CUT", 4.5)
GATE      = getattr(C, "GATE", "soft")
SPLIT     = getattr(C, "SPLIT", None)
N_SELECT  = getattr(C, "N_SELECT", 10)
CLUSTER_MODE      = getattr(C, "CLUSTER_MODE", "threshold")  # "threshold" (count emerges) | "fixed_k" (exactly target clusters)
CLUSTER_THRESHOLD = getattr(C, "CLUSTER_THRESHOLD", None)   # threshold mode: int subs; None -> data-relative auto
TITLE     = getattr(C, "TITLE", "antibody")
PYMOL_BASE= getattr(C, "PYMOL_BASE", C.STRUCT_DIR)
CDRset    = set(range(27,39)) | set(range(56,66)) | set(range(105,118))   # IMGT CDR loops
BACKBONE  = {"N","CA","C","O","OXT"}

# ---------------------------------------------------------------- geometry ----
def geom(pdb):
    """pos 'H45' -> {d_partner, d_cdr} using HEAVY side-chain atoms only."""
    s=PDBParser(QUIET=True).get_structure("x",pdb)[0]
    ch={c.id:c for c in s}
    if "H" not in ch or "L" not in ch: return {}
    hv=lambda a: a.element!="H"
    atoms={cid:np.array([a.coord for a in ch[cid].get_atoms() if hv(a)]) for cid in ch}
    cdr=[a.coord for cid in ("H","L") for res in ch[cid] if res.id[1] in CDRset for a in res if hv(a)]
    cdr=np.array(cdr)
    out={}
    for cid in ("H","L"):
        P=atoms["L" if cid=="H" else "H"]
        for res in ch[cid]:
            sc=[a for a in res if hv(a) and a.name not in BACKBONE]
            anchor=sc if sc else [a for a in res if a.name=="CA"]
            if not anchor: continue
            X=np.array([a.coord for a in anchor])
            dp=float(np.min(np.linalg.norm(P[None]-X[:,None],axis=2)))
            dc=float(np.min(np.linalg.norm(cdr[None]-X[:,None],axis=2))) if len(cdr) else 99.0
            out[f"{cid}{res.id[1]}"]=dict(d_partner=round(dp,2),d_cdr=round(dc,2))
    return out

GP=geom(C.PARENTAL_PDB)
GC={}
for pdb in glob.glob(os.path.join(C.STRUCT_DIR,"*.pdb")):
    GC[os.path.basename(pdb)[:-4]]=geom(pdb)

def role(cand,ch,imgt):
    key=f"{ch}{imgt}"; dp=[]; dc=[]
    for g in (GP, GC.get(cand,{})):
        if key in g: dp.append(g[key]["d_partner"]); dc.append(g[key]["d_cdr"])
    if not dp: return "none"
    if min(dp)<=CUT: return "interface"
    if min(dc)<=CUT: return "cdr"
    return "none"

# ------------------------------------------------------------- chemistry ------
VOL=dict(G=60,A=88,S=89,C=108,D=111,P=112,N=114,T=116,E=138,V=140,Q=144,H=153,
         M=163,I=166,L=167,K=168,R=173,F=190,Y=193,W=227)
KD =dict(I=4.5,V=4.2,L=3.8,F=2.8,C=2.5,M=1.9,A=1.8,G=-0.4,T=-0.7,S=-0.8,W=-0.9,
         Y=-1.3,P=-1.6,H=-3.2,E=-3.5,Q=-3.5,D=-3.5,N=-3.5,K=-3.9,R=-4.5)
POS=set("KRH"); NEG=set("DE"); NP=set("AVLIMFWGP")
chg=lambda a:1 if a in POS else(-1 if a in NEG else 0)
szc=lambda a:"small" if VOL[a]<120 else("medium" if VOL[a]<=160 else "large")
hyc=lambda a:"hydrophobic" if KD[a]>0 else("hydrophilic" if KD[a]<-2 else "neutral")
polc=lambda a:"nonpolar" if a in NP else "polar"
def props(r,n):
    f=[]
    if chg(r)!=chg(n): f.append("charge(%s->%s)"%({1:'+',0:'0',-1:'-'}[chg(r)],{1:'+',0:'0',-1:'-'}[chg(n)]))
    if szc(r)!=szc(n): f.append("size(%s->%s,%+dA3)"%(szc(r),szc(n),VOL[n]-VOL[r]))
    if {hyc(r),hyc(n)}=={"hydrophobic","hydrophilic"}: f.append("hydrophobicity(%s->%s)"%(hyc(r),hyc(n)))
    if polc(r)!=polc(n): f.append("polarity(%s->%s)"%(polc(r),polc(n)))
    return f
def risky(ps): return any(p.startswith(("charge","hydrophob")) or "small->large" in p or "large->small" in p for p in ps)
def severity(ps,rl):
    w=sum(3 if p.startswith(("charge","hydrophob")) else (2 if (p.startswith("size") and ("small->large" in p or "large->small" in p)) else 1) for p in ps)
    return w*(3 if rl=="interface" else (2 if rl=="cdr" else 1))
def number(seq,tag):
    dom=anarci([(tag,seq)],scheme="imgt",output=False)[0][0][0][0]; out=[]; i=0
    for (pos,ins),aa in dom:
        if aa=="-": continue
        out.append((i,pos)); i+=1
    return out

# --------------------------------------------------------------- analyse ------
rows=list(csv.DictReader(open(C.CSV)))
EXCLUDE=set(getattr(C,"EXTRA_EXCLUDE",[]))   # non-candidate rows to skip (e.g. a murine parental)
ref=[r for r in rows if r["name"]==C.REF_NAME][0]
cands=[r for r in rows if r["name"]!=C.REF_NAME and r["name"] not in EXCLUDE]
mapH,mapL=number(ref["VH"],"H"),number(ref["VL"],"L")
analysis={}; ROLES={}
for r in cands:
    nm=r["name"]; ROLES[nm]={}; al=[]
    for sref,sc,imap,ch in ((ref["VH"],r["VH"],mapH,"H"),(ref["VL"],r["VL"],mapL,"L")):
        for idx,imgt in imap:
            a,b=sref[idx],sc[idx]
            if a==b: continue
            ps=props(a,b); rl=role(nm,ch,imgt); rk=risky(ps)
            al.append(dict(chain=ch,imgt=imgt,ref=a,new=b,props=ps,role=rl,risky=rk,severity=severity(ps,rl if rk else "none")))
            ROLES[nm][f"{ch}{imgt}"]=dict(ref=a,new=b,role=rl,risky=rk)
    crit=[s for s in al if s["risky"] and s["role"] in ("interface","cdr")]
    analysis[nm]=dict(VH=r["VH"],VL=r["VL"],source=r.get("source",""),
        CNN_H=float(r.get("CNN_H",0)),CNN_L=float(r.get("CNN_L",0)),CNN_P=float(r.get("CNN_P",0)),
        ABB=float(r.get("ABB_confidence",0)),mut=int(r.get("mutations_from_original",len(al))),
        subs=al,n_sub=len(al),crit=crit,n_crit=len(crit),
        n_iface=sum(1 for s in crit if s["role"]=="interface"),
        n_cdr=sum(1 for s in crit if s["role"]=="cdr"),
        crit_risk=sum(s["severity"] for s in crit),
        risk_score=sum(s["severity"] for s in al))
names=[r["name"] for r in cands]
json.dump(ROLES,open("roles.json","w"),indent=1)

# ----------------------------------------------------------------- gate -------
if GATE=="hard":
    survivors=sorted(n for n in names if analysis[n]["n_iface"]==0); failed=sorted(set(names)-set(survivors))
else:
    survivors=sorted(names); failed=[]

# ---------------------------------------------------------- cluster/select ----
def hamming(a,b):
    A,B=analysis[a],analysis[b]
    return sum(x!=y for x,y in zip(A["VH"],B["VH"]))+sum(x!=y for x,y in zip(A["VL"],B["VL"]))
def key(n):
    a=analysis[n]; return (a["n_crit"],a["crit_risk"],a["risk_score"],-a["CNN_P"],a["mut"])
def auto_thresh(P):
    """data-relative default: ~0.3x the median pairwise VH+VL Hamming, min 1 sub.
       scales with each panel's own distance spread (chargefix vs framework-rewrite)."""
    if len(P)<3: return 1
    d=sorted(hamming(a,b) for a,b in itertools.combinations(P,2))
    return max(1,int(round(0.3*d[len(d)//2])))
def cluster_thresh(pool,t):
    """STAGE 1 (cluster, count emerges from data). Complete linkage cut at height t:
       every pair inside a cluster is <= t substitutions apart ('within t = same family').
       Returns {label: [members sorted best-first by the structural-risk key]}."""
    P=sorted(pool); m=len(P)
    if m==0: return {}
    if m==1: return {1:[P[0]]}
    M=np.zeros((m,m))
    for i,j in itertools.combinations(range(m),2): M[i,j]=M[j,i]=hamming(P[i],P[j])
    lab=fcluster(linkage(squareform(M),method="complete"),t=t,criterion="distance")
    cl={}
    for n,l in zip(P,lab): cl.setdefault(int(l),[]).append(n)
    return {i+1:sorted(v,key=key) for i,(_,v) in enumerate(sorted(cl.items()))}
def pick(cl,n):
    """STAGE 2 (choose n by quality). One best (lowest-risk) rep per cluster.
       clusters > n  -> keep the n best-quality reps (a lone outlier must earn its slot).
       clusters < n  -> all reps, then fill remaining slots with next-best members by quality."""
    reps=sorted((v[0] for v in cl.values()),key=key)
    if len(reps)>=n: return reps[:n]
    leftover=sorted((m for v in cl.values() for m in v[1:]),key=key)
    return reps+leftover[:n-len(reps)]
def cluster_fixed_k(pool,k):
    """OLD behaviour: force EXACTLY k clusters (Ward), one best rep each -> exactly k selected.
       The user fixes the cluster count; it is NOT derived from the data."""
    P=sorted(pool); m=len(P)
    if m<=k: return {i+1:[P[i]] for i in range(m)}
    M=np.zeros((m,m))
    for i,j in itertools.combinations(range(m),2): M[i,j]=M[j,i]=hamming(P[i],P[j])
    lab=cut_tree(linkage(squareform(M),method="ward"),n_clusters=k).flatten()
    cl={}
    for n,l in zip(P,lab): cl.setdefault(int(l)+1,[]).append(n)
    return {l:sorted(v,key=key) for l,v in cl.items()}
def run_pool(pool,n):
    """Returns (selected, clusters, info) where info=(mode, param, n_families)."""
    if CLUSTER_MODE=="fixed_k":
        cl=cluster_fixed_k(pool,n)
        sel=[cl[l][0] for l in sorted(cl)]
        return sel,cl,("fixed_k",n,len(cl))
    t=CLUSTER_THRESHOLD if CLUSTER_THRESHOLD is not None else auto_thresh(pool)
    cl=cluster_thresh(pool,t)
    return pick(cl,n),cl,("threshold",t,len(cl))
kw=lambda n,k:k in n.lower()
if SPLIT:
    close=[n for n in survivors if kw(n,SPLIT["close_kw"])]; diverse=[n for n in survivors if kw(n,SPLIT["diverse_kw"])]
    csel,ccl,ci=run_pool(close,SPLIT["n_close"]); dsel,dcl,di=run_pool(diverse,SPLIT["n_diverse"])
    selected=csel+dsel; clusters={"close":ccl,"diverse":dcl}
    thresh_info=[("close",)+ci+(SPLIT["n_close"],),("diverse",)+di+(SPLIT["n_diverse"],)]
else:
    selected,cl,info=run_pool(survivors,N_SELECT); clusters={"all":cl}
    thresh_info=[("all",)+info+(N_SELECT,)]
mindist=lambda n,pool:min(hamming(n,o) for o in pool if o!=n)
selected=sorted(selected,key=lambda n:-mindist(n,selected))
alld=[hamming(a,b) for a,b in itertools.combinations(selected,2)]
klass=lambda n:("close" if kw(n,SPLIT["close_kw"]) else "diverse") if SPLIT else "-"

# ---------------------------------------------------------------- report ------
L=[]; P=lambda *x:L.append(" ".join(str(i) for i in x))
P("="*80); P(TITLE+" - STRUCTURE-DERIVED DIVERSITY SELECTION (VH-VL interface aware)"); P("="*80)
P("Reference: %s | %d candidates | gate=%s | contact cutoff %.1f A"%(C.REF_NAME,len(names),GATE,CUT))
P("Role decided FROM STRUCTURE (ref WT + candidate mutant side chain, heavy atoms,")
P("closer contact wins). NO fixed IMGT list, NO rSASA, NO paratope:")
P("  interface = side chain within %.1f A of PARTNER chain  (VH-VL packing/stability)"%CUT)
P("  cdr       = else within %.1f A of a CDR loop            (Vernier-type CDR support)"%CUT)
P("  none      = contacts neither (incl. own-domain-core buried) = low risk")
P("'risky-critical' = risky chemistry change at an interface or cdr position.")
P("Selection key: fewest risky-critical (interface x3, cdr x2), crit_risk, total risk, CNN_P, mut.")
P("")
if CLUSTER_MODE=="fixed_k":
    P("CLUSTERING mode = fixed_k: forced to EXACTLY target clusters (Ward), one rep each.")
    P("  cluster count is set by the user (=target N), NOT derived from the data.")
    for tag,mode,param,k,n in thresh_info:
        P("  %-8s fixed_k = %d -> %d clusters, one representative each"%(tag,param,k))
else:
    P("CLUSTERING mode = threshold (two-stage; does NOT force one cluster per output slot):")
    P("  stage 1  complete-linkage cut at threshold t -> families form, count emerges from data")
    P("           (every pair inside a family is <= t VH+VL substitutions apart)")
    P("  stage 2  one lowest-risk rep per family; if families>target keep the best-quality reps")
    P("           (a lone outlier must earn its slot on quality, not just for being alone);")
    P("           if families<target, fill remaining slots with next-best members by quality.")
    src="config" if CLUSTER_THRESHOLD is not None else "auto (~0.3x median pairwise)"
    for tag,mode,param,k,n in thresh_info:
        P("  %-8s threshold t=%d subs [%s] -> %d families for target %d"%(tag,param,src,k,n))
if GATE=="hard": P(""); P("HARD GATE: %d/%d kept; dropped (>=1 interface risky-crit): %s"%(len(survivors),len(names),", ".join(failed) or "none"))
def block(title,cl):
    P(""); P("-"*80); P(title); P("-"*80)
    for l in sorted(cl):
        P(""); P("Cluster %d (%d):"%(l,len(cl[l])))
        for m in cl[l]:
            a=analysis[m]; mk="  <== SELECTED" if m in selected else ""
            P("   %-28s risky-crit=%d (iface=%d cdr=%d) crit_risk=%-3d CNN_P=%.3f mut=%-3d%s"%(
              m,a["n_crit"],a["n_iface"],a["n_cdr"],a["crit_risk"],a["CNN_P"],a["mut"],mk))
for kdkey,cl in clusters.items(): block(("%s pool"%kdkey).upper()+" -> %d families"%len(cl),cl)
P(""); P("-"*80); P("FINAL %d (ranked by uniqueness)"%len(selected)); P("-"*80)
P("Pairwise VH+VL Hamming: min %d mean %.1f max %d"%(min(alld),sum(alld)/len(alld),max(alld)) if len(selected)>1 else "n/a")
P("%-28s %-8s %-9s %-6s %-5s %-7s %-4s"%("name","class","riskyCrit","iface","cdr","CNN_P","mut"))
for n in selected:
    a=analysis[n]; P("%-28s %-8s %-9d %-6d %-5d %-7.3f %-4d"%(n,klass(n),a["n_crit"],a["n_iface"],a["n_cdr"],a["CNN_P"],a["mut"]))
P(""); P("="*80); P("PER-CANDIDATE structure-derived critical substitutions (selected set)"); P("="*80)
for n in selected:
    a=analysis[n]; P(""); P(">>> %s (%s) | %d subs | CNN_P %.3f | ABB %.3f | mut %d"%(n,klass(n),a["n_sub"],a["CNN_P"],a["ABB"],a["mut"]))
    if not a["crit"]: P("    no risky substitution contacts the VH-VL interface or a CDR loop.")
    for s in sorted(a["crit"],key=lambda x:(x["chain"],x["imgt"])):
        k2=f"{s['chain']}{s['imgt']}"
        dp=min([g[k2]["d_partner"] for g in (GP,GC.get(n,{})) if k2 in g] or [99])
        dc=min([g[k2]["d_cdr"]     for g in (GP,GC.get(n,{})) if k2 in g] or [99])
        P("      %s%-4d %s->%s  [%-9s] d_partner=%.1f d_cdr=%.1f  %s"%(s["chain"],s["imgt"],s["ref"],s["new"],s["role"],dp,dc,
          ", ".join(p for p in s["props"] if p.startswith(("charge","hydro")) or "small->large" in p or "large->small" in p)))
open("validation_report_structural.txt","w").write("\n".join(L))

with open("selected_structural.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["rank","name","class","source","VH","VL","CNN_H","CNN_L","CNN_P",
      "ABB_confidence","mut_from_ref","n_risky_critical","n_interface","n_cdr_support","crit_risk"])
    for i,n in enumerate(selected,1):
        a=analysis[n]; w.writerow([i,n,klass(n),a["source"],a["VH"],a["VL"],a["CNN_H"],a["CNN_L"],a["CNN_P"],
          a["ABB"],a["mut"],a["n_crit"],a["n_iface"],a["n_cdr"],a["crit_risk"]])
json.dump(dict(cutoff=CUT,gate=GATE,selected=selected,failed=failed,
   interface_positions=sorted({f"{s['chain']}{s['imgt']}" for n in names for s in analysis[n]["crit"] if s["role"]=="interface"}),
   cdr_positions=sorted({f"{s['chain']}{s['imgt']}" for n in names for s in analysis[n]["crit"] if s["role"]=="cdr"})),
   open("selection_structural.json","w"),indent=1)

# ----------------------------------------------------------------- PyMOL ------
def cat(rec):
    if not rec["risky"]: return "other"
    return {"interface":"risky_interface","cdr":"risky_cdr","none":"risky_away"}[rec["role"]]
SUBS={}
for nm,pos in ROLES.items():
    d={c:{"H":[],"L":[]} for c in ("other","risky_interface","risky_cdr","risky_away")}
    for k,rec in pos.items(): d[cat(rec)][k[0]].append(k[1:])
    SUBS[nm]=d
W=[]; w=lambda *x:W.append(" ".join(str(i) for i in x))
w("# %s - structure-derived substitution view (VH-VL interface aware)"%TITLE)
w("# red=risky@VH-VL interface | orange=risky@CDR support | yellow=risky points away | green lines=other | blue=CDRs")
w("python"); w("from pymol import cmd"); w("import os"); w("")
w("# ===================== EDIT THIS ONE LINE ONLY ====================="); w('BASE = r"%s"'%PYMOL_BASE)
w("# =================================================================="); w("")
w('CDR_RANGE="27-38+56-65+105-117"')
w('COLORS={"other":"palegreen","risky_interface":"red","risky_cdr":"orange","risky_away":"yellow"}')
w("PARENTAL=%r"%os.path.basename(C.PARENTAL_PDB)); w("SUBS=%s"%json.dumps(SUBS)); w("")
w('cmd.reinitialize(); cmd.bg_color("white"); cmd.set("cartoon_transparency",0.15); cmd.set("stick_radius",0.22)')
w('cmd.load(os.path.join(BASE,PARENTAL),"parental"); cmd.hide("everything","parental"); cmd.show("cartoon","parental")')
w('cmd.color("gray70","parental"); cmd.set("cartoon_transparency",0.5,"parental")'); w("")
w("for name in sorted(SUBS):")
w('    cmd.load(os.path.join(BASE,name+".pdb"),name); cmd.super(name,"parental")')
w('    cmd.hide("everything",name); cmd.show("cartoon",name); cmd.color("wheat",name)')
w("    for c,col in COLORS.items():")
w('        for ch in ("H","L"):')
w("            rs=SUBS[name][c][ch]")
w("            if not rs: continue")
w('            sel="%s and chain %s and resi %s and (sidechain or name CA)"%(name,ch,"+".join(rs))')
w('            if c=="other": cmd.show("lines",sel); cmd.color(col,sel)')
w('            else: cmd.show("sticks",sel); cmd.color(col,sel); cmd.set("stick_radius",0.22,sel)')
w("    cmd.disable(name)")
w('cmd.color("blue","(chain H and resi %s) or (chain L and resi %s)"%(CDR_RANGE,CDR_RANGE)); cmd.deselect()'); w("")
w("_cands=sorted(SUBS)")
w("def only(name):")
w('    for c in _cands: cmd.disable(c)')
w('    cmd.enable(name); cmd.enable("parental"); cmd.hide("sticks","parental")')
w('    for ch in ("H","L"):')
w('        rs=SUBS[name]["risky_interface"][ch]')
w("        if not rs: continue")
w('        ps="parental and chain %s and resi %s and (sidechain or name CA)"%(ch,"+".join(rs))')
w('        cmd.show("sticks",ps); cmd.color("gray80",ps); cmd.set("stick_radius",0.40,ps)')
w('    cmd.orient("parental or "+name)')
w("def cyc(i=0): only(_cands[int(i)%len(_cands)]); print('showing',_cands[int(i)%len(_cands)])")
w('cmd.extend("only",only); cmd.extend("cyc",cyc); only(_cands[0])')
w('print("Loaded parental + %d candidates. Use:  only NAME   or   cyc N"%len(_cands))')
w("python end")
open("case_substitutions.pml","w").write("\n".join(W))

for tag,mode,param,k,n in thresh_info:
    print("CLUSTERS %-8s %s -> %d clusters  (target %d)"%(tag,("t=%d subs"%param if mode=="threshold" else "fixed_k=%d"%param),k,n))
print("SELECTED %d%s"%(len(selected)," | pairwise Hamming min %d mean %.1f max %d"%(min(alld),sum(alld)/len(alld),max(alld)) if len(selected)>1 else ""))
print("interface positions:",json.load(open("selection_structural.json"))["interface_positions"])
print("cdr positions:",json.load(open("selection_structural.json"))["cdr_positions"])
print("wrote: validation_report_structural.txt, selected_structural.csv, roles.json, selection_structural.json, case_substitutions.pml")
for n in selected: print("  ",n)
